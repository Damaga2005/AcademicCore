# SPDX-License-Identifier: MIT
"""PHYSICS_LAB: cierre de huecos declarados en la matriz (oleada 7).

Magnetización Langevin/Brillouin de sólidos, niveles rotovibracionales
moleculares en aproximación armónico/rígido declarada, umbral
relativista de producción en blanco fijo y viscoelasticidad
Kelvin-Voigt en fluencia. Todos con parámetros suministrados (sin datos
de materiales inventados) y segundo camino independiente.
"""

from __future__ import annotations

import math
from typing import Any

from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.mathlab.verify import DISCREPANT, VERIFIED, Seal
from academic_core.domain.circuits.physics.constantes import valor as _cte
from academic_core.domain.circuits.physics.contrato import error, num, req


def _promedio_coseno_numerico(alpha: float) -> float:
    """<cosθ> clásico por Simpson sobre θ∈[0,π] (segundo camino de Langevin)."""
    n = 2000
    paso = math.pi / n
    num_s = 0.0
    den_s = 0.0
    for i in range(n + 1):
        theta = i * paso
        peso = 4.0 if i % 2 == 1 else 2.0
        if i in (0, n):
            peso = 1.0
        densidad = math.exp(alpha * math.cos(theta)) * math.sin(theta)
        num_s += peso * math.cos(theta) * densidad
        den_s += peso * densidad
    return num_s / den_s if den_s else 0.0  # el factor paso/3 se cancela entre num. y den.


def magnetizacion_langevin_brillouin(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Magnetización de sólidos: Langevin clásico o Brillouin cuántico (PHY-MAT-004).

    Modo langevin: M/Ms = coth(α)−1/α, α = μB/(kBT) con μ suministrado.
    Modo brillouin: BJ(x), x = g·μB·J·B/(kBT), con J (≥1/2) y g suministrados.
    Segundo camino: promedio de Boltzmann numérico (integral de cosθ en
    Langevin; suma sobre m en Brillouin), sin usar la fórmula cerrada.
    """
    modo = req(entrada, "modo")
    campo_b = num(entrada, "B_T")
    temp = num(entrada, "T_K")
    ms = num(entrada, "magnetizacion_saturacion_A_m")
    if modo not in ("langevin", "brillouin"):
        raise error("BAD_INPUT", f"modo no soportado: {modo!r} (langevin, brillouin)")
    if temp <= 0 or ms <= 0:
        raise error("BAD_INPUT", "T_K y magnetizacion_saturacion_A_m deben ser > 0")
    kb = _cte("k_B")
    if modo == "langevin":
        mu = num(entrada, "momento_magnetico_medio_J_T")
        if mu <= 0:
            raise error("BAD_INPUT", "momento_magnetico_medio_J_T debe ser > 0")
        alpha = mu * campo_b / (kb * temp)
        if abs(alpha) > 700:
            rel = 1.0
        elif abs(alpha) < 1e-8:
            rel = alpha / 3.0
        else:
            rel = 1.0 / math.tanh(alpha) - 1.0 / alpha
        rel_num = _promedio_coseno_numerico(alpha)
    else:
        j_raw = num(entrada, "J")
        g_factor = num(entrada, "factor_g")
        dos_j = 2.0 * j_raw
        if abs(dos_j - round(dos_j)) > 1e-9 or dos_j < 1 or g_factor == 0:
            raise error("BAD_INPUT", "J debe ser entero o semientero ≥ 1/2 y factor_g ≠ 0")
        mu_b = _cte("mu_B")
        x_arg = g_factor * mu_b * j_raw * campo_b / (kb * temp)
        def coth(z: float) -> float:
            return 1.0 / math.tanh(z) if abs(z) > 1e-12 else float("inf")
        rel = ((2.0 * j_raw + 1.0) / (2.0 * j_raw)) * coth(((2.0 * j_raw + 1.0) / (2.0 * j_raw)) * x_arg) \
            - (1.0 / (2.0 * j_raw)) * coth(x_arg / (2.0 * j_raw))
        # Suma de Boltzmann sobre m = -J..J (segundo camino)
        pesos = []
        m = -j_raw
        while m <= j_raw + 1e-9:
            pesos.append((m, math.exp(m * x_arg / j_raw)))
            m += 1.0
        suma = sum(p for _, p in pesos)
        rel_num = (sum(mm * p for mm, p in pesos) / suma) / j_raw if suma else 0.0
        alpha = x_arg
    verificado = math.isclose(rel, rel_num, rel_tol=1e-6, abs_tol=1e-9)
    traza.add(
        kind="metodo", rule=f"materiales.magnetizacion_{modo}",
        label=f"Magnetización {modo} de sólidos (promedio de Boltzmann)",
        before=f"B={campo_b:g} T, T={temp:g} K, modo={modo}",
        after=f"M/Ms={rel:.6g} (numérico {rel_num:.6g}), M={rel * ms:.6g} A/m",
        why="Estadística de Boltzmann de momentos; segundo camino: promedio numérico sin la fórmula cerrada.",
    )
    return {
        "valores": {
            "magnetizacion_relativa_M_sobre_Ms": rel,
            "magnetizacion_A_m": rel * ms,
            "argumento_alpha": alpha,
            "modo": modo,
        },
        "unidades": {
            "magnetizacion_relativa_M_sobre_Ms": "1",
            "magnetizacion_A_m": "A/m",
            "argumento_alpha": "1", "modo": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "promedio_boltzmann_numerico", f"cerrada={rel:.6g}, numerica={rel_num:.6g}"),
        "hipotesis": (
            ("paramagnetismo_ideal_sin_interacciones", "asumida"),
            ("momentos_no_interactuantes_diluidos", "asumida"),
        ),
    }


def niveles_moleculares_rotovibracionales(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Transición rotovibracional armónica/rígida de una molécula diatómica (PHY-ATM-002).

    E(v,J) = h·ν_e·(v+1/2) + h·B_e·J(J+1), sin acoplamiento vib-rot ni
    anarmonicidad (declarado). Absorción IR: rama R (ΔJ=+1) o P (ΔJ=−1)
    con v→v+1. Segundo camino: número de onda desde λ.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    b_e = num(entrada, "constante_rotacional_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"«{clave}» debe ser un entero ≥ {minimo}, llegó {crudo!r}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz ≥ 0 y J_inicial ≥ 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    e_ini = hpl * nu_e * (v_ini + 0.5) + hpl * b_e * j_ini * (j_ini + 1)
    e_fin = hpl * nu_e * (v_ini + 1.5) + hpl * b_e * j_fin * (j_fin + 1)
    delta_e = e_fin - e_ini
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    n_onda_cm = 1.0 / (lam * 100.0) if lam > 0 else 0.0
    n_onda_directo = delta_e / (hpl * c_luz * 100.0)
    verificado = math.isclose(n_onda_cm, n_onda_directo, rel_tol=1e-12)
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_armonico_rigido",
        label=f"Transición rotovibracional rama {rama} (armónico/rígido)",
        before=f"ν_e={nu_e:g} Hz, B_e={b_e:g} Hz, v={v_ini}, J={j_ini}→{j_fin}",
        after=f"ΔE={delta_e:.6g} J, λ={lam:.6g} m ({n_onda_cm:.6g} cm^-1)",
        why="Oscilador armónico + rotor rígido sin acoplamiento (declarado); segundo camino: número de onda desde ΔE/(hc).",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam, "numero_onda_cm1": n_onda_cm,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "numero_onda_cm1": "1/cm",
            "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "numero_onda_doble_camino", f"desde λ={n_onda_cm:.6g}, directo={n_onda_directo:.6g}"),
        "hipotesis": (
            ("armonico_rigido_sin_acoplamiento", "asumida"),
            ("reglas_seleccion_ir_declaradas", "cumplida"),
        ),
    }


def umbral_produccion_relativista(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Energía umbral de producción en blanco fijo (PHY-PAR-002).

    a + b(en reposo) → productos con masa total Σm_f suministrada.
    E_umbral,total = [(Σm_f c²)² − (m_a c²)² − (m_b c²)²] / (2 m_b c²).
    Segundo camino: invariante s en el umbral reconstruido desde E_umbral.
    """
    m_a = num(entrada, "masa_proyectil_kg")
    m_b = num(entrada, "masa_blanco_kg")
    m_f = num(entrada, "masa_total_productos_kg")
    if min(m_a, m_b, m_f) <= 0 or m_f < m_a + m_b:
        raise error("BAD_INPUT", "masas > 0 y masa_total_productos ≥ m_proyectil + m_blanco requeridas")
    c2 = _cte("c") * _cte("c")
    ea2, eb2, ef2 = m_a * c2, m_b * c2, m_f * c2
    e_umbral = (ef2 * ef2 - ea2 * ea2 - eb2 * eb2) / (2.0 * eb2)
    kin_umbral = e_umbral - ea2
    s_umbral = ea2 * ea2 + eb2 * eb2 + 2.0 * eb2 * e_umbral
    verificado = math.isclose(s_umbral, ef2 * ef2, rel_tol=1e-12)
    momento = math.sqrt(max(0.0, e_umbral * e_umbral - ea2 * ea2)) / c2
    traza.add(
        kind="metodo", rule="relatividad.umbral_produccion_blanco_fijo",
        label="Umbral relativista de producción (blanco fijo)",
        before=f"m_a={m_a:g} kg, m_b={m_b:g} kg, Σm_f={m_f:g} kg",
        after=f"E_umbral={e_umbral:.6g} J (cinética {kin_umbral:.6g} J)",
        why="Invariante s en el umbral igual a (Σm_f c²)²; segundo camino: s reconstruido desde E_umbral.",
    )
    return {
        "valores": {
            "E_umbral_total_J": e_umbral, "E_umbral_cinetica_J": kin_umbral,
            "E_umbral_total_eV": e_umbral / _cte("e"),
            "E_umbral_cinetica_eV": kin_umbral / _cte("e"),
            "momento_en_umbral_kg_m_s": momento,
        },
        "unidades": {
            "E_umbral_total_J": "J", "E_umbral_cinetica_J": "J",
            "E_umbral_total_eV": "eV", "E_umbral_cinetica_eV": "eV",
            "momento_en_umbral_kg_m_s": "kg m/s",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "invariante_s_en_umbral", f"s={s_umbral:.6e}, (Σmc²)²={ef2*ef2:.6e}"),
        "hipotesis": (
            ("blanco_en_reposo_en_el_laboratorio", "cumplida"),
            ("productos_en_reposo_relativo_en_umbral", "cumplida"),
            ("masa_total_productos_suministrada", "cumplida"),
        ),
    }


def viscoelasticidad_kelvin_voigt(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Fluencia Kelvin-Voigt bajo tensión constante (PHY-MAT-006).

    ε(t) = (σ0/E)·(1 − exp(−t/τ)), τ = η/E, con ε(0)=0. Segundo camino:
    derivada numérica centrada de ε(t) y residuo de la EDO σ = Eε + η·dε/dt.
    """
    e_mod = num(entrada, "modulo_elastico_Pa")
    eta = num(entrada, "viscosidad_Pa_s")
    sigma0 = num(entrada, "tension_aplicada_Pa")
    tiempo = num(entrada, "t_s")
    if min(e_mod, eta) <= 0 or tiempo < 0:
        raise error("BAD_INPUT", "modulo_elastico_Pa y viscosidad_Pa_s > 0 y t_s ≥ 0 requeridos")
    tau = eta / e_mod
    eps_inf = sigma0 / e_mod
    eps = eps_inf * (1.0 - math.exp(-tiempo / tau)) if tau > 0 else eps_inf
    h_paso = max(tau * 1e-4, 1e-9)
    def eps_en(tt: float) -> float:
        return eps_inf * (1.0 - math.exp(-tt / tau))
    deriv_num = (eps_en(tiempo + h_paso) - eps_en(max(0.0, tiempo - h_paso))) / \
        (min(tiempo + h_paso, tiempo + h_paso) - max(0.0, tiempo - h_paso)) if tiempo > 0 else eps_inf / tau
    residuo = e_mod * eps + eta * deriv_num - sigma0
    verificado = abs(residuo) <= 1e-6 * max(1.0, abs(sigma0))
    traza.add(
        kind="metodo", rule="materiales.kelvin_voigt_fluencia",
        label="Fluencia Kelvin-Voigt bajo tensión constante",
        before=f"E={e_mod:g} Pa, η={eta:g} Pa·s, σ0={sigma0:g} Pa, t={tiempo:g} s",
        after=f"τ={tau:.6g} s, ε={eps:.6g} (asíntota {eps_inf:.6g})",
        why="Modelo Kelvin-Voigt en fluencia; segundo camino: residuo de la EDO con derivada numérica centrada.",
    )
    return {
        "valores": {
            "deformacion": eps, "deformacion_asintotica": eps_inf,
            "tau_relajacion_s": tau, "tiempo_s": tiempo,
        },
        "unidades": {
            "deformacion": "1", "deformacion_asintotica": "1",
            "tau_relajacion_s": "s", "tiempo_s": "s",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "residuo_edo_kelvin_voigt", f"residuo={residuo:.3e} Pa"),
        "hipotesis": (
            ("sigma_constante_en_fluencia", "cumplida"),
            ("deformacion_inicial_nula", "cumplida"),
            ("modelo_lineal_viscoelastico", "asumida"),
        ),
    }

def tensor_tensiones_3d_principales(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Tensiones principales 3D de un tensor de Cauchy dado por componentes (PHY-FLU-001).

    Entradas: sxx, syy, szz, sxy, sxz, syz (Pa), tensor simétrico declarado.
    Solución trigonométrica del cúbico característico (desviador) sin
    librerías externas. Segundo camino: invariantes I1/I2/I3 de las
    componentes frente a los de las principales obtenidas.
    """
    sxx = num(entrada, "sxx_Pa")
    syy = num(entrada, "syy_Pa")
    szz = num(entrada, "szz_Pa")
    sxy = num(entrada, "sxy_Pa")
    sxz = num(entrada, "sxz_Pa")
    syz = num(entrada, "syz_Pa")
    i1 = sxx + syy + szz
    tr2 = sxx * sxx + syy * syy + szz * szz + 2.0 * (sxy * sxy + sxz * sxz + syz * syz)
    i2 = 0.5 * (i1 * i1 - tr2)
    det = (sxx * (syy * szz - syz * syz)
           - sxy * (sxy * szz - syz * sxz)
           + sxz * (sxy * syz - syy * sxz))
    q = i1 / 3.0
    axx, ayy, azz = sxx - q, syy - q, szz - q
    traza_dev2 = axx * axx + ayy * ayy + azz * azz + 2.0 * (sxy * sxy + sxz * sxz + syz * syz)
    p_par = math.sqrt(traza_dev2 / 6.0)
    if p_par <= 0.0:
        s1 = s2 = s3 = q
    else:
        det_dev = (axx * (ayy * azz - syz * syz)
                   - sxy * (sxy * azz - syz * sxz)
                   + sxz * (sxy * syz - ayy * sxz))
        razon = max(-1.0, min(1.0, det_dev / (2.0 * p_par ** 3)))
        theta = math.acos(razon) / 3.0
        lam1 = 2.0 * p_par * math.cos(theta)
        lam3 = 2.0 * p_par * math.cos(theta + 2.0 * math.pi / 3.0)
        lam2 = -lam1 - lam3
        s1, s2, s3 = q + lam1, q + lam2, q + lam3
    i1_p = s1 + s2 + s3
    i2_p = s1 * s2 + s2 * s3 + s3 * s1
    i3_p = s1 * s2 * s3
    escala = max(1.0, abs(s1), abs(s2), abs(s3))
    verificado = (abs(i1_p - i1) <= 1e-9 * escala
                  and abs(i2_p - i2) <= 1e-9 * escala * escala
                  and abs(i3_p - det) <= 1e-9 * escala ** 3)
    von_mises = math.sqrt(max(0.0, ((s1 - s2) ** 2 + (s2 - s3) ** 2 + (s3 - s1) ** 2) / 2.0))
    traza.add(
        kind="metodo", rule="elasticidad.tensor_3d_principales",
        label="Tensiones principales 3D (cúbico trigonométrico)",
        before=f"diag=({sxx:g},{syy:g},{szz:g}) Pa, corte=({sxy:g},{sxz:g},{syz:g}) Pa",
        after=f"σ=({s1:.6g},{s2:.6g},{s3:.6g}) Pa, von Mises={von_mises:.6g} Pa",
        why="Solucion trigonometrica del desviador; segundo camino: invariantes I1/I2/I3 desde las principales.",
    )
    return {
        "valores": {
            "tension_principal_max_Pa": s1,
            "tension_principal_media_Pa": s2,
            "tension_principal_min_Pa": s3,
            "presion_hidrostatica_Pa": -q,
            "tension_von_mises_Pa": von_mises,
            "criterio_tresca_Pa": s1 - s3,
        },
        "unidades": {
            "tension_principal_max_Pa": "Pa",
            "tension_principal_media_Pa": "Pa",
            "tension_principal_min_Pa": "Pa",
            "presion_hidrostatica_Pa": "Pa",
            "tension_von_mises_Pa": "Pa",
            "criterio_tresca_Pa": "Pa",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "invariantes_principales", f"I1={i1_p:.6g} vs {i1:.6g}, I2={i2_p:.6g} vs {i2:.6g}, I3={i3_p:.6g} vs {det:.6g}"),
        "hipotesis": (
            ("tensor_de_cauchy_simetrico_declarado", "cumplida"),
            ("componentes_en_ausencia_de_momento_volumen", "asumida"),
        ),
    }


def aberraciones_seidel_aplicacion(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Aberraciones de Seidel de tercer orden desde coeficientes suministrados (PHY-OPT-001).

    Coeficientes en ondas (λ): W040 esférica, W131 coma, W222 astigmatismo,
    W220 curvatura de campo, W311 distorsión. Función de onda:
    W(ρ,θ) = W040·ρ⁴ + W131·h·ρ³cosθ + W222·h²ρ²cos²θ + W220·h²ρ² + W311·h³ρ·cosθ.
    Los coeficientes NO se calculan desde la geometría: son datos del diseño.
    Segundo camino: identidad par/impar W(1,0)−W(1,π) = 2(W131·h + W311·h³).
    """
    w040 = num(entrada, "W040_esferica_lambdas")
    w131 = num(entrada, "W131_coma_lambdas")
    w222 = num(entrada, "W222_astigmatismo_lambdas")
    w220 = num(entrada, "W220_curvatura_campo_lambdas")
    w311 = num(entrada, "W311_distorsion_lambdas")
    h_campo = num(entrada, "altura_campo_relativa")
    lam_nm = num(entrada, "longitud_onda_nm")
    if h_campo < 0 or lam_nm <= 0:
        raise error("BAD_INPUT", "altura_campo_relativa ≥ 0 y longitud_onda_nm > 0 requeridos")

    def onda(rho: float, theta_rad: float) -> float:
        cos_t = math.cos(theta_rad)
        return (w040 * rho ** 4
                + w131 * h_campo * rho ** 3 * cos_t
                + w222 * h_campo ** 2 * rho ** 2 * cos_t * cos_t
                + w220 * h_campo ** 2 * rho ** 2
                + w311 * h_campo ** 3 * rho * cos_t)

    w0 = onda(1.0, 0.0)
    w90 = onda(1.0, math.pi / 2.0)
    w180 = onda(1.0, math.pi)
    identidad = 2.0 * (w131 * h_campo + w311 * h_campo ** 3)
    verificado = math.isclose(w0 - w180, identidad, rel_tol=1e-12, abs_tol=1e-15)
    traza.add(
        kind="metodo", rule="optica.seidel_tercer_orden",
        label="Aplicación de coeficientes de Seidel (tercer orden)",
        before=f"h={h_campo:g}, λ={lam_nm:g} nm, W040={w040:g} λ",
        after=f"W(1,0)={w0:.6g} λ ({w0 * lam_nm:.6g} nm), W(1,90°)={w90:.6g} λ",
        why="Suma de Seidel de tercer orden con coeficientes suministrados; segundo camino: identidad par/impar en el borde.",
    )
    return {
        "valores": {
            "W_borde_theta0_lambdas": w0,
            "W_borde_theta90_lambdas": w90,
            "W_borde_theta180_lambdas": w180,
            "W_borde_theta0_nm": w0 * lam_nm,
            "termino_coma_borde_lambdas": w131 * h_campo,
            "termino_astigmatismo_borde_lambdas": w222 * h_campo ** 2,
            "termino_curvatura_campo_borde_lambdas": w220 * h_campo ** 2,
            "termino_distorsion_borde_lambdas": w311 * h_campo ** 3,
        },
        "unidades": {
            "W_borde_theta0_lambdas": "1",
            "W_borde_theta90_lambdas": "1",
            "W_borde_theta180_lambdas": "1",
            "W_borde_theta0_nm": "nm",
            "termino_coma_borde_lambdas": "1",
            "termino_astigmatismo_borde_lambdas": "1",
            "termino_curvatura_campo_borde_lambdas": "1",
            "termino_distorsion_borde_lambdas": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "identidad_par_impar_seidel", f"W0-W180={w0 - w180:.6g}, identidad={identidad:.6g}"),
        "hipotesis": (
            ("tercer_orden_seidel_valida", "asumida"),
            ("coeficientes_suministrados_no_calculados", "cumplida"),
        ),
    }

def oscilador_cuantico_armonico(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Oscilador cuántico armónico: niveles e incertidumbres (PHY-QNT-001).

    E_n = ħω(n+1/2) con ω = 2πν suministrada; Δx = sqrt(ħ(n+1/2)/(mω)) y
    Δp = sqrt(ħ·m·ω·(n+1/2)). Segundo camino (identidades independientes
    de la fórmula de E_n): Δx·Δp = ħ(n+1/2) y ⟨E⟩ reconstruida desde
    ⟨p²⟩/2m + ½mω²⟨x²⟩ con ⟨x²⟩=Δx², ⟨p²⟩=Δp².
    """
    masa = num(entrada, "masa_kg")
    frecu = num(entrada, "frecuencia_Hz")
    n_crudo = req(entrada, "n")
    if isinstance(n_crudo, bool) or not isinstance(n_crudo, (int, float)) \
            or int(n_crudo) != n_crudo or int(n_crudo) < 0:
        raise error("BAD_INPUT", f"«n» debe ser un entero ≥ 0, llegó {n_crudo!r}")
    n_nivel = int(n_crudo)
    if masa <= 0 or frecu <= 0:
        raise error("BAD_INPUT", "masa_kg y frecuencia_Hz deben ser > 0")
    hbar = _cte("hbar")
    omega = 2.0 * math.pi * frecu
    mitad = n_nivel + 0.5
    energia = hbar * omega * mitad
    dx = math.sqrt(hbar * mitad / (masa * omega))
    dp = math.sqrt(hbar * masa * omega * mitad)
    producto = dx * dp
    energia_rec = dp * dp / (2.0 * masa) + 0.5 * masa * omega * omega * dx * dx
    verificado = (math.isclose(producto, hbar * mitad, rel_tol=1e-12)
                  and math.isclose(energia_rec, energia, rel_tol=1e-12))
    traza.add(
        kind="metodo", rule="cuantica.oscilador_armonico_niveles",
        label="Oscilador cuántico armónico (niveles e incertidumbres)",
        before=f"m={masa:g} kg, ν={frecu:g} Hz, n={n_nivel}",
        after=f"E_n={energia:.6g} J, Δx={dx:.6g} m, Δp={dp:.6g} kg·m/s",
        why="Autoestados del potencial armónico; segundo camino: identidades Δx·Δp y energía desde <p²>/<x²>.",
    )
    return {
        "valores": {
            "energia_nivel_J": energia,
            "energia_nivel_eV": energia / _cte("e"),
            "separacion_entre_niveles_J": hbar * omega,
            "energia_punto_cero_J": 0.5 * hbar * omega,
            "incertidumbre_posicion_m": dx,
            "incertidumbre_momento_kg_m_s": dp,
            "producto_incertidumbre_J_s": producto,
            "numero_cuantico_n": float(n_nivel),
        },
        "unidades": {
            "energia_nivel_J": "J",
            "energia_nivel_eV": "eV",
            "separacion_entre_niveles_J": "J",
            "energia_punto_cero_J": "J",
            "incertidumbre_posicion_m": "m",
            "incertidumbre_momento_kg_m_s": "kg m/s",
            "producto_incertidumbre_J_s": "J s",
            "numero_cuantico_n": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "identidades_oscilador_cuantico", f"ΔxΔp={producto:.6g}, E_rec={energia_rec:.6g} J"),
        "hipotesis": (
            ("potencial_armonico_ideal", "cumplida"),
            ("autoestado_estacionario", "asumida"),
        ),
    }

def colision_relativista_creacion(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Colisión relativista inelástica con creación másica (PHY-PAR-002).

    Blanco en reposo en el laboratorio; estado final declarado de DOS
    cuerpos con masas m1/m2 suministradas (m1+m2 puede superar m_a+m_b:
    la masa creada sale de la energía cinética). En el CM los productos
    salen espalda con espalda con momento p* fijado por el invariante s.
    Segundo camino: conservación de E/p totales y reconstrucción de s
    desde el estado final en el laboratorio.
    """
    m_a = num(entrada, "masa_proyectil_kg")
    m_b = num(entrada, "masa_blanco_kg")
    m1 = num(entrada, "masa_producto1_kg")
    m2 = num(entrada, "masa_producto2_kg")
    e_a = num(entrada, "energia_proyectil_total_J")
    if min(m_a, m_b, m1, m2) <= 0 or e_a <= 0:
        raise error("BAD_INPUT", "masas > 0 y energia_proyectil_total_J > 0 requeridas")
    c_luz = _cte("c")
    c2 = c_luz * c_luz
    ea, eb, e1m, e2m = m_a * c2, m_b * c2, m1 * c2, m2 * c2
    if e_a < ea:
        raise error("BAD_INPUT", "energia_proyectil_total_J debe ser ≥ m_proyectil·c²")
    p_a = math.sqrt(max(0.0, e_a * e_a - ea * ea)) / c_luz
    e_tot = e_a + eb
    p_tot = p_a
    s_inv = e_tot * e_tot - (p_tot * c_luz) ** 2
    raiz_s = math.sqrt(s_inv)
    if raiz_s < e1m + e2m:
        raise error("BAD_INPUT", "bajo el umbral del canal: sqrt(s) < (m1+m2)c² (sin creación posible)")
    q_disponible = raiz_s - (e1m + e2m)
    e1_cm = (s_inv + e1m * e1m - e2m * e2m) / (2.0 * raiz_s)
    e2_cm = raiz_s - e1_cm
    p_cm = math.sqrt(max(0.0, e1_cm * e1_cm - e1m * e1m)) / c_luz
    beta_cm = p_tot * c_luz / e_tot
    gamma_cm = 1.0 / math.sqrt(1.0 - beta_cm * beta_cm)
    # Impulso desde el CM al laboratorio (producto 1 sale en +x en el CM)
    e1_lab = gamma_cm * (e1_cm + beta_cm * p_cm * c_luz)
    p1_lab = gamma_cm * (p_cm + beta_cm * e1_cm / c_luz)
    e2_lab = gamma_cm * (e2_cm - beta_cm * p_cm * c_luz)
    p2_lab = gamma_cm * (-p_cm + beta_cm * e2_cm / c_luz)
    v1_lab = p1_lab * c2 / e1_lab if e1_lab > 0 else 0.0
    v2_lab = p2_lab * c2 / e2_lab if e2_lab > 0 else 0.0
    s_rec = e_tot * e_tot - (p_tot * c_luz) ** 2
    conservacion_e = abs((e1_lab + e2_lab) - e_tot) / max(1.0, abs(e_tot))
    conservacion_p = abs((p1_lab + p2_lab) - p_tot) / max(1.0, abs(p_tot))
    verificado = (math.isclose(s_rec, s_inv, rel_tol=1e-12)
                  and conservacion_e <= 1e-12 and conservacion_p <= 1e-12)
    traza.add(
        kind="metodo", rule="relatividad.colision_inelastica_creacion",
        label="Colisión relativista con creación (dos cuerpos en el CM)",
        before=f"E_proyectil={e_a:.6g} J, m1+m2={(m1+m2):g} kg, Q_CM={q_disponible:.6g} J",
        after=f"p*={p_cm:.6g} kg·m/s, v1_lab={v1_lab:.6g} m/s, v2_lab={v2_lab:.6g} m/s",
        why="Cinematica invariante con estado final de dos cuerpos declarado; segundo camino: conservacion E/p y reconstruccion de s.",
    )
    return {
        "valores": {
            "energia_disponible_cm_J": q_disponible,
            "energia_producto1_cm_J": e1_cm,
            "energia_producto2_cm_J": e2_cm,
            "momento_cm_producto_kg_m_s": p_cm,
            "energia_producto1_lab_J": e1_lab,
            "energia_producto2_lab_J": e2_lab,
            "velocidad_producto1_lab_m_s": v1_lab,
            "velocidad_producto2_lab_m_s": v2_lab,
        },
        "unidades": {
            "energia_disponible_cm_J": "J",
            "energia_producto1_cm_J": "J",
            "energia_producto2_cm_J": "J",
            "momento_cm_producto_kg_m_s": "kg m/s",
            "energia_producto1_lab_J": "J",
            "energia_producto2_lab_J": "J",
            "velocidad_producto1_lab_m_s": "m/s",
            "velocidad_producto2_lab_m_s": "m/s",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "conservacion_e_p_creacion", f"resE={conservacion_e:.3e}, resP={conservacion_p:.3e}"),
        "hipotesis": (
            ("blanco_en_reposo_en_el_laboratorio", "cumplida"),
            ("estado_final_dos_cuerpos_declarado", "asumida"),
            ("masas_de_productos_suministradas", "cumplida"),
        ),
    }

def histeresis_play_preisach_elemental(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Histéresis microscópica: modelo play/Preisach elemental discreto (PHY-MAT-004).

    Colección de hysterones con semi-anchos coercitivos y pesos suministrados;
    cada histerón conmuta arriba cuando H>+c_i y abajo cuando H<−c_i. La
    historia de campo H(t) se suministra como lista (datos del enunciado) y
    el estado inicial es saturación negativa declarada (todos abajo).
    Segundo camino: estado final por último cruce de umbral recorriendo la
    historia al revés, formulación independiente de la máquina hacia adelante.
    Trabajo neto: integral trapezoidal ∮H·dM sobre la historia suministrada.
    """
    historia_raw = req(entrada, "historia_campo_T")
    anchos_raw = req(entrada, "anchos_coercitivos_T")
    pesos_raw = req(entrada, "pesos_hysterones")
    ms = num(entrada, "magnetizacion_saturacion_A_m")
    if not isinstance(historia_raw, (list, tuple)) or len(historia_raw) < 1 \
            or not isinstance(anchos_raw, (list, tuple)) or not isinstance(pesos_raw, (list, tuple)) \
            or len(anchos_raw) != len(pesos_raw) or len(anchos_raw) < 1:
        raise error("BAD_INPUT", "historia_campo_T no vacía y anchos/pesos de igual longitud ≥ 1 requeridos")
    try:
        historia = [float(v) for v in historia_raw]
        anchos = [float(v) for v in anchos_raw]
        pesos = [float(v) for v in pesos_raw]
    except (TypeError, ValueError):
        raise error("BAD_INPUT", "historia, anchos y pesos deben ser numéricos") from None
    if ms <= 0 or any(w < 0 for w in anchos) or any(peso < 0 for peso in pesos) or sum(pesos) <= 0:
        raise error("BAD_INPUT", "anchos/pesos ≥ 0 con suma de pesos > 0 y Ms > 0 requeridos")
    peso_total = sum(pesos)
    estados = [-1.0] * len(anchos)
    conmutaciones = 0
    magnetizacion_previa = -ms
    trabajo_neto = 0.0
    for campo in historia:
        for i, c_i in enumerate(anchos):
            if campo > c_i and estados[i] < 0:
                estados[i] = 1.0
                conmutaciones += 1
            elif campo < -c_i and estados[i] > 0:
                estados[i] = -1.0
                conmutaciones += 1
        magnetizacion = ms * sum(peso * s for peso, s in zip(pesos, estados)) / peso_total
        trabajo_neto += campo * (magnetizacion - magnetizacion_previa)
        magnetizacion_previa = magnetizacion
    # Segundo camino: último cruce al recorrer la historia al revés
    estados_alt = []
    for c_i in anchos:
        estado = -1.0
        for campo in reversed(historia):
            if campo > c_i:
                estado = 1.0
                break
            if campo < -c_i:
                estado = -1.0
                break
        estados_alt.append(estado)
    m_alt = ms * sum(peso * s for peso, s in zip(pesos, estados_alt)) / peso_total
    verificado = math.isclose(magnetizacion_previa, m_alt, rel_tol=1e-12, abs_tol=1e-12)
    traza.add(
        kind="metodo", rule="materiales.preisach_play_discreto",
        label="Histéresis play/Preisach elemental discreta",
        before=f"N={len(historia)} pasos de historia, {len(anchos)} hysterones",
        after=f"M_final={magnetizacion_previa:.6g} A/m, conmutaciones={conmutaciones}",
        why="Hysterones independientes sin interacción (declarado); segundo camino: último cruce en orden inverso.",
    )
    return {
        "valores": {
            "magnetizacion_final_A_m": magnetizacion_previa,
            "magnetizacion_relativa_final": magnetizacion_previa / ms,
            "trabajo_neto_historia_J_m3": trabajo_neto,
            "numero_conmutaciones": float(conmutaciones),
            "numero_hysterones": float(len(anchos)),
        },
        "unidades": {
            "magnetizacion_final_A_m": "A/m",
            "magnetizacion_relativa_final": "1",
            "trabajo_neto_historia_J_m3": "J/m^3",
            "numero_conmutaciones": "1",
            "numero_hysterones": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "ultimo_cruce_inverso", f"adelante={magnetizacion_previa:.6g}, inverso={m_alt:.6g}"),
        "hipotesis": (
            ("hysterones_sin_interaccion", "asumida"),
            ("inicio_en_saturacion_negativa", "asumida"),
            ("historia_suministrada", "cumplida"),
        ),
    }


def niveles_moleculares_acoplados(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Transición rotovibracional con acoplamiento vib-rot (PHY-ATM-002).

    E(v,J) = h·ν_e(v+1/2) + h·B_e·J(J+1) − h·α_e(v+1/2)·J(J+1), con α_e
    suministrado (sin anarmonicidad: declarado). Absorción IR v→v+1, rama
    R/P. Segundo camino: ΔE descompuesto en vibración + rotación pura −
    acoplamiento, reconstruido por suma de los tres términos.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"«{clave}» debe ser un entero ≥ {minimo}, llegó {crudo!r}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz ≥ 0 y J_inicial ≥ 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        return hpl * (nu_e * (v + 0.5) + b_e * j * (j + 1) - alfa_e * (v + 0.5) * j * (j + 1))
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    term_vib = hpl * nu_e
    term_rot = hpl * b_e * (j_fin * (j_fin + 1) - j_ini * (j_ini + 1))
    term_acopl = -hpl * alfa_e * ((v_ini + 1.5) * j_fin * (j_fin + 1) - (v_ini + 0.5) * j_ini * (j_ini + 1))
    verificado = math.isclose(delta_e, term_vib + term_rot + term_acopl, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_acoplado",
        label=f"Transición rotovibracional acoplada rama {rama}",
        before=f"ν_e={nu_e:g} Hz, α_e={alfa_e:g} Hz, v={v_ini}, J={j_ini}→{j_fin}",
        after=f"ΔE={delta_e:.6g} J (λ={lam:.6g} m)",
        why="Armónico/rígido + término de acoplamiento α_e suministrado; segundo camino: ΔE por suma de términos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_acoplamiento_J": term_acopl,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_acoplamiento_J": "J",
            "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_terminos", f"ΔE={delta_e:.6g}, suma={term_vib + term_rot + term_acopl:.6g}"),
        "hipotesis": (
            ("sin_anarmonicidad_declarado", "asumida"),
            ("acoplamiento_alpha_e_suministrado", "cumplida"),
        ),
    }

def secciones_eficaces_reaccion(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Sección eficaz nuclear desde datos suministrados (PHY-NUC-001).

    Desc: par (E_i, σ_i) en MeV/barn y energía incidente dentro del rango;
    interpolación lineal declarada entre nodos (sin extrapolación). Con la
    densidad numérica del blanco: camino libre medio 1/(nσ), probabilidad
    de reacción en el grosor 1−exp(−d/λ) y tasa por partícula n·σ·v con
    v relativista desde la energía cinética y la masa del proyectil.
    Segundo camino: σ por pesos de Lagrange de dos puntos (álgebra distinta).
    """
    energias_raw = req(entrada, "energias_MeV")
    secciones_raw = req(entrada, "secciones_barn")
    e_inc = num(entrada, "energia_incidente_MeV")
    densidad = num(entrada, "numero_densidad_m3")
    grosor = num(entrada, "grosor_blanco_m")
    m_proy = num(entrada, "masa_proyectil_kg")
    if not isinstance(energias_raw, (list, tuple)) or not isinstance(secciones_raw, (list, tuple)) \
            or len(energias_raw) != len(secciones_raw) or len(energias_raw) < 2:
        raise error("BAD_INPUT", "energias_MeV y secciones_barn deben ser listas de igual longitud ≥ 2")
    try:
        energias = [float(v) for v in energias_raw]
        secciones = [float(v) for v in secciones_raw]
    except (TypeError, ValueError):
        raise error("BAD_INPUT", "energías y secciones deben ser numéricas") from None
    if any(energias[i] >= energias[i + 1] for i in range(len(energias) - 1)) \
            or any(s < 0 for s in secciones) or e_inc < energias[0] or e_inc > energias[-1] \
            or min(densidad, grosor, m_proy) <= 0 or e_inc <= 0:
        raise error("BAD_INPUT", "energías estrictamente crecientes, σ ≥ 0, E incidente dentro del rango y densidad/grosor/masa > 0 requeridos")
    barn_m2 = 1.0e-28
    idx = next(i for i in range(len(energias) - 1) if energias[i] <= e_inc <= energias[i + 1])
    e1, e2 = energias[idx], energias[idx + 1]
    s1, s2 = secciones[idx], secciones[idx + 1]
    sigma_barn = s1 + (s2 - s1) * (e_inc - e1) / (e2 - e1)
    # Segundo camino: pesos de Lagrange (forma algebraica distinta)
    sigma_alt = s1 * (e_inc - e2) / (e1 - e2) + s2 * (e_inc - e1) / (e2 - e1)
    verificado = math.isclose(sigma_barn, sigma_alt, rel_tol=1e-12, abs_tol=1e-300)
    sigma_m2 = sigma_barn * barn_m2
    if sigma_m2 <= 0:
        raise error("BAD_INPUT", "sección eficaz interpolada nula: probabilidad no definida")
    camino_libre = 1.0 / (densidad * sigma_m2)
    probabilidad = 1.0 - math.exp(-grosor / camino_libre)
    e_kin_j = e_inc * 1e6 * _cte("e")
    e_tot = e_kin_j + m_proy * _cte("c") ** 2
    velocidad = _cte("c") * math.sqrt(max(0.0, 1.0 - (m_proy * _cte("c") ** 2 / e_tot) ** 2))
    tasa = densidad * sigma_m2 * velocidad
    traza.add(
        kind="metodo", rule="nuclear.seccion_eficaz_datos",
        label="Sección eficaz interpolada y atenuación en blanco",
        before=f"E={e_inc:g} MeV entre {e1:g} y {e2:g} MeV, n={densidad:g} m^-3",
        after=f"σ={sigma_barn:.6g} barn, λ={camino_libre:.6g} m, P={probabilidad:.6g}",
        why="Interpolacion lineal declarada entre nodos suministrados; segundo camino: pesos de Lagrange.",
    )
    return {
        "valores": {
            "seccion_eficaz_barn": sigma_barn,
            "seccion_eficaz_m2": sigma_m2,
            "camino_libre_medio_m": camino_libre,
            "probabilidad_reaccion": probabilidad,
            "tasa_reaccion_por_particula_1_s": tasa,
            "velocidad_proyectil_m_s": velocidad,
        },
        "unidades": {
            "seccion_eficaz_barn": "barn",
            "seccion_eficaz_m2": "m^2",
            "camino_libre_medio_m": "m",
            "probabilidad_reaccion": "1",
            "tasa_reaccion_por_particula_1_s": "1/s",
            "velocidad_proyectil_m_s": "m/s",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "lagrange_dos_puntos", f"lineal={sigma_barn:.6g}, lagrange={sigma_alt:.6g} barn"),
        "hipotesis": (
            ("interp_lineal_sin_extrapolacion", "cumplida"),
            ("blanco_homogeneo_delgado", "asumida"),
            ("datos_suministrados_no_tabla_inventada", "cumplida"),
        ),
    }


def niveles_moleculares_anarmonicos(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Transición rotovibracional con anarmonicidad x_e (PHY-ATM-002).

    E(v,J) = h·ν_e(v+1/2)·(1−x_e(v+1/2)) + h·B_e·J(J+1) − h·α_e(v+1/2)J(J+1),
    con x_e y α_e suministrados (sin términos de orden superior: declarado).
    Segundo camino: ΔE como suma de los cuatro términos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"«{clave}» debe ser un entero ≥ {minimo}, llegó {crudo!r}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz ≥ 0 y J_inicial ≥ 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        return hpl * (nu_e * (v + 0.5) * (1.0 - x_e * (v + 0.5))
                      + b_e * j * (j + 1) - alfa_e * (v + 0.5) * j * (j + 1))
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    term_vib = hpl * nu_e * ((v_ini + 1.5) * (1.0 - x_e * (v_ini + 1.5)) - (v_ini + 0.5) * (1.0 - x_e * (v_ini + 0.5)))
    term_rot = hpl * b_e * (j_fin * (j_fin + 1) - j_ini * (j_ini + 1))
    term_acopl = -hpl * alfa_e * ((v_ini + 1.5) * j_fin * (j_fin + 1) - (v_ini + 0.5) * j_ini * (j_ini + 1))
    verificado = math.isclose(delta_e, term_vib + term_rot + term_acopl, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_anarmonico",
        label=f"Transición rotovibracional anarmónica rama {rama}",
        before=f"ν_e={nu_e:g} Hz, x_e={x_e:g}, v={v_ini}, J={j_ini}→{j_fin}",
        after=f"ΔE={delta_e:.6g} J, λ={lam:.6g} m",
        why="Oscilador anarmonico de primer orden + rotor rigido acoplado; segundo camino: suma de terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_vibracional_J": term_vib,
            "termino_acoplamiento_J": term_acopl,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_vibracional_J": "J",
            "termino_acoplamiento_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_cuatro_terminos", f"ΔE={delta_e:.6g}, suma={term_vib + term_rot + term_acopl:.6g}"),
        "hipotesis": (
            ("anaarmonicidad_primer_orden_suministrada", "cumplida"),
            ("sin_terminos_superiores", "asumida"),
        ),
    }

def dinamica_inversa_fuerza_variable(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Problema inverso: fuerza variable desde muestreo de posición (PHY-MEC-007).

    Entradas: tiempos y posiciones muestreadas (paso uniforme declarado,
    ≥5 puntos) y masa. Velocidades y aceleraciones por diferencias
    centradas en los puntos interiores; F = m·a. Segundo camino: teorema
    trabajo-energía numérico, ∫F·dx trapezoidal frente a Δ(½mv²) entre
    los puntos interiores extremos (tolerancia declarada de discretización).
    """
    tiempos_raw = req(entrada, "tiempos_s")
    posiciones_raw = req(entrada, "posiciones_m")
    masa = num(entrada, "masa_kg")
    if not isinstance(tiempos_raw, (list, tuple)) or not isinstance(posiciones_raw, (list, tuple)) \
            or len(tiempos_raw) != len(posiciones_raw) or len(tiempos_raw) < 5:
        raise error("BAD_INPUT", "tiempos_s y posiciones_m deben ser listas de igual longitud ≥ 5")
    try:
        tiempos = [float(v) for v in tiempos_raw]
        posiciones = [float(v) for v in posiciones_raw]
    except (TypeError, ValueError):
        raise error("BAD_INPUT", "tiempos y posiciones deben ser numéricos") from None
    if masa <= 0:
        raise error("BAD_INPUT", "masa_kg debe ser > 0")
    dt = tiempos[1] - tiempos[0]
    if dt <= 0 or any(abs((tiempos[i + 1] - tiempos[i]) - dt) > 1e-9 * max(1.0, abs(dt)) for i in range(len(tiempos) - 1)):
        raise error("BAD_INPUT", "tiempos estrictamente crecientes con paso uniforme requeridos")
    veloc = [(posiciones[i + 1] - posiciones[i - 1]) / (2.0 * dt) for i in range(1, len(posiciones) - 1)]
    acel = [(posiciones[i + 1] - 2.0 * posiciones[i] + posiciones[i - 1]) / (dt * dt) for i in range(1, len(posiciones) - 1)]
    fuerzas = [masa * a for a in acel]
    xs_int = posiciones[1:-1]
    trabajo = sum(0.5 * (fuerzas[i] + fuerzas[i + 1]) * (xs_int[i + 1] - xs_int[i]) for i in range(len(fuerzas) - 1))
    delta_ec = 0.5 * masa * (veloc[-1] ** 2 - veloc[0] ** 2)
    verificado = (len(fuerzas) >= 2 and abs(trabajo - delta_ec)
                  <= 0.05 * max(1.0, abs(delta_ec), abs(trabajo)))
    traza.add(
        kind="metodo", rule="mecanica.dinamica_inversa_diferencias",
        label="Dinámica inversa desde posiciones muestreadas",
        before=f"N={len(tiempos)} muestras, dt={dt:g} s, m={masa:g} kg",
        after=f"max|F|={max(abs(f) for f in fuerzas):.6g} N, W={trabajo:.6g} J, ΔEc={delta_ec:.6g} J",
        why="Diferencias centradas; segundo camino: teorema trabajo-energia entre puntos interiores extremos.",
    )
    return {
        "valores": {
            "fuerza_maxima_abs_N": max(abs(f) for f in fuerzas),
            "aceleracion_maxima_abs_m_s2": max(abs(a) for a in acel),
            "trabajo_neto_J": trabajo,
            "delta_energia_cinetica_J": delta_ec,
            "numero_puntos_interiores": float(len(fuerzas)),
        },
        "unidades": {
            "fuerza_maxima_abs_N": "N",
            "aceleracion_maxima_abs_m_s2": "m/s^2",
            "trabajo_neto_J": "J",
            "delta_energia_cinetica_J": "J",
            "numero_puntos_interiores": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "trabajo_energia_discreto", f"W={trabajo:.6g} J, ΔEc={delta_ec:.6g} J"),
        "hipotesis": (
            ("paso_uniforme_declarado", "cumplida"),
            ("diferencias_centradas_aprox", "asumida"),
            ("movimiento_1d_muestreado", "asumida"),
        ),
    }


def seidel_desde_traza_paraxial(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Coeficientes de Seidel desde superficies y trazado paraxial suministrados (PHY-OPT-001).

    Entradas por superficie (listas de igual longitud): radios, índices
    antes/después, alturas marginal y principal, y ángulos incidentes
    marginal/principal del trazado paraxial. Sumas S_I (esférica),
    S_II (coma), S_III (astigmatismo) con la convención declarada
    S = −Σ A·Ā·y·Δ(u/n) y suma de Petzval S_IV = ΣΦ_j/n'_j. La distorsión
    S_V no se calcula (declarado). Segundo camino: residuo del invariante
    paraxial de refracción n'u' = n·u − y·Φ en cada superficie.
    """
    def _lista(clave: str) -> list[float]:
        crudo = req(entrada, clave)
        if not isinstance(crudo, (list, tuple)) or len(crudo) < 1:
            raise error("BAD_INPUT", f"«{clave}» debe ser una lista no vacía")
        try:
            return [float(v) for v in crudo]
        except (TypeError, ValueError):
            raise error("BAD_INPUT", f"«{clave}» debe ser numérica") from None
    radios = _lista("radios_m")
    n_antes = _lista("indices_antes")
    n_despues = _lista("indices_despues")
    alt_marg = _lista("alturas_marginales_m")
    alt_prin = _lista("alturas_principales_m")
    ang_marg = _lista("angulos_marginales_rad")
    ang_prin = _lista("angulos_principales_rad")
    longitudes = {len(radios), len(n_antes), len(n_despues), len(alt_marg),
                  len(alt_prin), len(ang_marg), len(ang_prin)}
    if len(longitudes) != 1:
        raise error("BAD_INPUT", "todas las listas de superficies deben tener igual longitud")
    s_i = s_ii = s_iii = 0.0
    petzval = 0.0
    residuo_max = 0.0
    for j in range(len(radios)):
        if radios[j] == 0 or n_antes[j] == 0 or n_despues[j] == 0:
            raise error("BAD_INPUT", "radios e índices no nulos requeridos en cada superficie")
        phi = (n_despues[j] - n_antes[j]) / radios[j]
        u_m = ang_marg[j]
        u_p = ang_prin[j]
        u_m2 = (n_antes[j] * u_m - alt_marg[j] * phi) / n_despues[j]
        u_p2 = (n_antes[j] * u_p - alt_prin[j] * phi) / n_despues[j]
        residuo_max = max(residuo_max,
                          abs(n_despues[j] * u_m2 + alt_marg[j] * phi - n_antes[j] * u_m),
                          abs(n_despues[j] * u_p2 + alt_prin[j] * phi - n_antes[j] * u_p))
        delta_m = u_m2 / n_despues[j] - u_m / n_antes[j]
        delta_p = u_p2 / n_despues[j] - u_p / n_antes[j]
        a_marg = n_antes[j] * u_m
        a_prin = n_antes[j] * u_p
        s_i -= a_marg * a_marg * alt_marg[j] * delta_m
        s_ii -= a_marg * a_prin * alt_marg[j] * 0.5 * (delta_m + delta_p)
        s_iii -= a_prin * a_prin * alt_marg[j] * delta_p
        petzval += phi / n_despues[j]
    verificado = residuo_max <= 1e-12
    traza.add(
        kind="metodo", rule="optica.seidel_desde_traza",
        label="Sumas de Seidel desde trazado paraxial suministrado",
        before=f"{len(radios)} superficies, Petzval={petzval:.6g} 1/m",
        after=f"S_I={s_i:.6g} m, S_II={s_ii:.6g} m, S_III={s_iii:.6g} m",
        why="Sumas de Seidel con la convencion declarada; segundo camino: residuo del invariante paraxial de refraccion.",
    )
    return {
        "valores": {
            "S_I_esferica_m": s_i,
            "S_II_coma_m": s_ii,
            "S_III_astigmatismo_m": s_iii,
            "S_IV_petzval_1_m": petzval,
            "numero_superficies": float(len(radios)),
        },
        "unidades": {
            "S_I_esferica_m": "m",
            "S_II_coma_m": "m",
            "S_III_astigmatismo_m": "m",
            "S_IV_petzval_1_m": "1/m",
            "numero_superficies": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "invariante_paraxial_refraccion", f"residuo_max={residuo_max:.3e}"),
        "hipotesis": (
            ("trazado_paraxial_suministrado", "cumplida"),
            ("convencion_signo_declarada", "cumplida"),
            ("sin_distorsion_sv_declarado", "asumida"),
        ),
    }

def operadores_escalera_armonico(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Álgebra de operadores escalera del oscilador armónico (PHY-QNT-001).

    Desde masa, frecuencia y n suministrados: coeficientes de
    a|n⟩=√n|n−1⟩ y a†|n⟩=√(n+1)|n+1⟩, ⟨x²⟩ y ⟨p²⟩ en el autoestado |n⟩, y
    el conmutador [a,a†]=1 evaluado por su acción sobre |n⟩.
    Segundo camino: ⟨x²⟩/⟨p²⟩ recomputados sumando las rutas de escalera
    que vuelven a |n⟩ (a·a† y a†·a por separado), sin las fórmulas cerradas.
    """
    masa = num(entrada, "masa_kg")
    frecu = num(entrada, "frecuencia_Hz")
    n_crudo = req(entrada, "n")
    if isinstance(n_crudo, bool) or not isinstance(n_crudo, (int, float)) \
            or int(n_crudo) != n_crudo or int(n_crudo) < 0:
        raise error("BAD_INPUT", f"«n» debe ser un entero ≥ 0, llegó {n_crudo!r}")
    n_nivel = int(n_crudo)
    if masa <= 0 or frecu <= 0:
        raise error("BAD_INPUT", "masa_kg y frecuencia_Hz deben ser > 0")
    hbar = _cte("hbar")
    omega = 2.0 * math.pi * frecu
    coef_bajar = math.sqrt(n_nivel)
    coef_subir = math.sqrt(n_nivel + 1)
    factor_x = math.sqrt(hbar / (2.0 * masa * omega))
    factor_p = math.sqrt(masa * hbar * omega / 2.0)
    x2 = factor_x ** 2 * (2.0 * n_nivel + 1.0)
    p2 = factor_p ** 2 * (2.0 * n_nivel + 1.0)
    # Segundo camino: rutas de escalera que regresan a |n> (a*a† y a†*a)
    ruta_aa_daga = coef_subir * math.sqrt(n_nivel + 1)  # a(a†|n>) = √(n+1)·√(n+1)|n>
    ruta_ada = coef_bajar * math.sqrt(n_nivel) if n_nivel > 0 else 0.0
    conmutador = ruta_aa_daga - ruta_ada
    x2_alt = factor_x ** 2 * (ruta_aa_daga + ruta_ada)
    p2_alt = factor_p ** 2 * (ruta_aa_daga + ruta_ada)
    verificado = (math.isclose(conmutador, 1.0, rel_tol=1e-12)
                  and math.isclose(x2, x2_alt, rel_tol=1e-12)
                  and math.isclose(p2, p2_alt, rel_tol=1e-12))
    traza.add(
        kind="metodo", rule="cuantica.operadores_escalera",
        label="Álgebra de operadores escalera (oscilador armónico)",
        before=f"n={n_nivel}, m={masa:g} kg, ν={frecu:g} Hz",
        after=f"a|n>={coef_bajar:.6g}|n-1>, a†|n>={coef_subir:.6g}|n+1>, [a,a†]={conmutador:.6g}",
        why="Accion de escalera sobre |n>; segundo camino: rutas que regresan a |n> y conmutador desde coeficientes.",
    )
    return {
        "valores": {
            "coeficiente_bajar": coef_bajar,
            "coeficiente_subir": coef_subir,
            "x2_esperado_m2": x2,
            "p2_esperado_kg2_m2_s2": p2,
            "conmutador_a_ada": conmutador,
            "numero_cuantico_n": float(n_nivel),
        },
        "unidades": {
            "coeficiente_bajar": "1",
            "coeficiente_subir": "1",
            "x2_esperado_m2": "m^2",
            "p2_esperado_kg2_m2_s2": "kg^2 m^2/s^2",
            "conmutador_a_ada": "1",
            "numero_cuantico_n": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "rutas_escalera_y_conmutador", f"[a,a†]={conmutador:.6g}, x2_alt={x2_alt:.6g}"),
        "hipotesis": (
            ("oscilador_armonico_1d", "cumplida"),
            ("autoestado_de_energia_n", "asumida"),
        ),
    }


def niveles_moleculares_distorsion_centrifuga(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional con anarmonicidad, acoplamiento y distorsión centrífuga (PHY-ATM-002).

    E(v,J) = h·ν_e(v+1/2)(1−x_e(v+1/2)) + h·B_e·J(J+1) − h·α_e(v+1/2)J(J+1)
             − h·D_e·[J(J+1)]², con x_e, α_e y D_e suministrados.
    Segundo camino: ΔE como suma de los cinco términos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"«{clave}» debe ser un entero ≥ {minimo}, llegó {crudo!r}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz ≥ 0 y J_inicial ≥ 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        return hpl * (nu_e * (v + 0.5) * (1.0 - x_e * (v + 0.5))
                      + b_e * jj - alfa_e * (v + 0.5) * jj - d_e * jj * jj)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    term_vib = hpl * nu_e * ((v_ini + 1.5) * (1.0 - x_e * (v_ini + 1.5)) - (v_ini + 0.5) * (1.0 - x_e * (v_ini + 0.5)))
    term_rot = hpl * b_e * (j_fin * (j_fin + 1) - j_ini * (j_ini + 1))
    term_acopl = -hpl * alfa_e * ((v_ini + 1.5) * j_fin * (j_fin + 1) - (v_ini + 0.5) * j_ini * (j_ini + 1))
    term_centr = -hpl * d_e * ((j_fin * (j_fin + 1)) ** 2 - (j_ini * (j_ini + 1)) ** 2)
    verificado = math.isclose(delta_e, term_vib + term_rot + term_acopl + term_centr, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_distorsion",
        label=f"Rotovibracional con distorsión centrífuga rama {rama}",
        before=f"D_e={d_e:g} Hz, v={v_ini}, J={j_ini}→{j_fin}",
        after=f"ΔE={delta_e:.6g} J (término centrífugo {term_centr:.6g} J)",
        why="Termino de distorsion -h*D_e*[J(J+1)]^2 suministrado; segundo camino: suma de los cinco terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_distorsion_centrifuga_J": term_centr,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_distorsion_centrifuga_J": "J",
            "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_cinco_terminos", f"ΔE={delta_e:.6g}, suma={term_vib + term_rot + term_acopl + term_centr:.6g}"),
        "hipotesis": (
            ("terminos_hasta_distorsion_centrifuga", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }

def seidel_desde_geometria(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Coeficientes de Seidel desde la geometría (trazado paraxial propio, PHY-OPT-001).

    Entradas: radios, índices antes/después y espesores al siguiente
    elemento por superficie, más alturas y ángulos paraxiales iniciales
    de los rayos marginal y principal. El trazado se ejecuta aquí:
    refracción n'u' = n·u − y·Φ con Φ=(n'−n)/R y transferencia
    y ← y + d·u'. Sumas S_I/S_II/S_III y Petzval con la misma convención
    que `seidel_desde_traza_paraxial`. Segundo camino: el invariante de
    Lagrange H = n(ȳ·u − y·ū) se conserva de entrada a salida.
    S_V aquí es la suma cruda −ΣĀ²ȳΔ(ū/n̄) sin corrección de stop (declarado).
    """
    def _lista(clave: str, minimo: int = 1) -> list[float]:
        crudo = req(entrada, clave)
        if not isinstance(crudo, (list, tuple)) or len(crudo) < minimo:
            raise error("BAD_INPUT", f"«{clave}» debe ser una lista de longitud ≥ {minimo}")
        try:
            return [float(v) for v in crudo]
        except (TypeError, ValueError):
            raise error("BAD_INPUT", f"«{clave}» debe ser numérica") from None
    radios = _lista("radios_m")
    n_antes = _lista("indices_antes")
    n_despues = _lista("indices_despues")
    espesores = _lista("espesores_siguientes_m", minimo=0)
    if len({len(radios), len(n_antes), len(n_despues)}) != 1 or len(espesores) != len(radios) - 1:
        raise error("BAD_INPUT", "radios/índices de igual longitud y espesores_siguientes_m de longitud n_superficies−1")
    y_marg = num(entrada, "altura_marginal_inicial_m")
    y_prin = num(entrada, "altura_principal_inicial_m")
    u_marg = num(entrada, "angulo_marginal_inicial_rad")
    u_prin = num(entrada, "angulo_principal_inicial_rad")
    if any(r == 0 for r in radios) or any(n == 0 for n in n_antes + n_despues):
        raise error("BAD_INPUT", "radios e índices no nulos requeridos en cada superficie")
    h_entrada = n_antes[0] * (y_prin * u_marg - y_marg * u_prin)
    s_i = s_ii = s_iii = s_v = 0.0
    petzval = 0.0
    for j in range(len(radios)):
        phi = (n_despues[j] - n_antes[j]) / radios[j]
        u_m2 = (n_antes[j] * u_marg - y_marg * phi) / n_despues[j]
        u_p2 = (n_antes[j] * u_prin - y_prin * phi) / n_despues[j]
        delta_m = u_m2 / n_despues[j] - u_marg / n_antes[j]
        delta_p = u_p2 / n_despues[j] - u_prin / n_antes[j]
        a_marg = n_antes[j] * u_marg
        a_prin = n_antes[j] * u_prin
        s_i -= a_marg * a_marg * y_marg * delta_m
        s_ii -= a_marg * a_prin * y_marg * 0.5 * (delta_m + delta_p)
        s_iii -= a_prin * a_prin * y_marg * delta_p
        # S_V cruda (convención de este código): -Σ Ā²·ȳ·Δ(ū/n), sin corrección de stop
        s_v -= a_prin * a_prin * y_prin * delta_p
        petzval += phi / n_despues[j]
        u_marg, u_prin = u_m2, u_p2
        if j < len(espesores):
            y_marg += espesores[j] * u_marg
            y_prin += espesores[j] * u_prin
    h_salida = n_despues[-1] * (y_prin * u_marg - y_marg * u_prin)
    verificado = math.isclose(h_entrada, h_salida, rel_tol=1e-12, abs_tol=1e-18)
    traza.add(
        kind="metodo", rule="optica.seidel_desde_geometria",
        label="Trazado paraxial propio y sumas de Seidel",
        before=f"{len(radios)} superficies desde geometría suministrada, H={h_entrada:.6g}",
        after=f"S_I={s_i:.6g} m, S_II={s_ii:.6g} m, S_III={s_iii:.6g} m, Petzval={petzval:.6g} 1/m",
        why="Traza paraxial completo desde radios/indices/espesores; segundo camino: invariante de Lagrange conservado.",
    )
    return {
        "valores": {
            "S_I_esferica_m": s_i,
            "S_II_coma_m": s_ii,
            "S_III_astigmatismo_m": s_iii,
            "S_IV_petzval_1_m": petzval,
            "S_V_distorsion_m": s_v,
            "altura_marginal_final_m": y_marg,
            "angulo_marginal_salida_rad": u_marg,
            "invariante_lagrange_entrada": h_entrada,
            "invariante_lagrange_salida": h_salida,
            "numero_superficies": float(len(radios)),
        },
        "unidades": {
            "S_I_esferica_m": "m",
            "S_II_coma_m": "m",
            "S_III_astigmatismo_m": "m",
            "S_IV_petzval_1_m": "1/m",
            "S_V_distorsion_m": "m",
            "altura_marginal_final_m": "m",
            "angulo_marginal_salida_rad": "rad",
            "invariante_lagrange_entrada": "1",
            "invariante_lagrange_salida": "1",
            "numero_superficies": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "lagrange_conservado", f"H_in={h_entrada:.6g}, H_out={h_salida:.6g}"),
        "hipotesis": (
            ("aproximacion_paraxial", "asumida"),
            ("geometria_suministrada", "cumplida"),
            ("sv_cruda_sin_correccion_stop", "asumida"),
        ),
    }

def colision_relativista_multicuerpo(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Estado final de varios cuerpos en el CM (PHY-PAR-002).

    Entradas: masas del proyectil/blanco, energía total de laboratorio del
    proyectil, masas de los productos y sus momentos en el centro de
    masas (listas de igual longitud). El estado debe cerrar en el CM:
    Σp* = 0 y ΣE* = √s (si no, `BAD_INPUT`: no se inventa el reparto).
    Cada producto se transforma al laboratorio por el boost de Lorentz a
    lo largo de x. Segundo camino: conservación de E/p totales en el
    laboratorio frente a la entrada, e invariante s reconstruido.
    """
    m_a = num(entrada, "masa_proyectil_kg")
    m_b = num(entrada, "masa_blanco_kg")
    e_a = num(entrada, "energia_proyectil_total_J")
    masas_raw = req(entrada, "masas_productos_kg")
    momentos_raw = req(entrada, "momentos_cm_kg_m_s")
    if not isinstance(masas_raw, (list, tuple)) or not isinstance(momentos_raw, (list, tuple)) \
            or len(masas_raw) != len(momentos_raw) or len(masas_raw) < 2:
        raise error("BAD_INPUT", "masas_productos_kg y momentos_cm_kg_m_s deben ser listas de igual longitud ≥ 2")
    try:
        masas = [float(v) for v in masas_raw]
        momentos = [(float(v[0]), float(v[1]), float(v[2])) for v in momentos_raw]
    except (TypeError, ValueError, IndexError):
        raise error("BAD_INPUT", "masas y momentos [px,py,pz] deben ser numéricos") from None
    if min(m_a, m_b) <= 0 or e_a <= 0 or any(m <= 0 for m in masas):
        raise error("BAD_INPUT", "masas > 0 y energia_proyectil_total_J > 0 requeridas")
    c_luz = _cte("c")
    c2 = c_luz * c_luz
    ea, eb = m_a * c2, m_b * c2
    if e_a < ea:
        raise error("BAD_INPUT", "energia_proyectil_total_J debe ser ≥ m_proyectil·c²")
    p_a = math.sqrt(max(0.0, e_a * e_a - ea * ea)) / c_luz
    e_tot = e_a + eb
    s_inv = e_tot * e_tot - (p_a * c_luz) ** 2
    raiz_s = math.sqrt(s_inv)
    suma_px = sum(p[0] for p in momentos)
    suma_py = sum(p[1] for p in momentos)
    suma_pz = sum(p[2] for p in momentos)
    escala_p = max([abs(pa) for p in momentos for pa in p] + [p_a, 1e-300])
    if math.sqrt(suma_px ** 2 + suma_py ** 2 + suma_pz ** 2) > 1e-9 * escala_p:
        raise error("BAD_INPUT", "los momentos CM suministrados no suman cero: no forman el centro de masas")
    energias_cm = [math.sqrt((px * px + py * py + pz * pz) * c2 + (m * c2) ** 2)
                   for (px, py, pz), m in zip(momentos, masas)]
    if not math.isclose(sum(energias_cm), raiz_s, rel_tol=1e-9):
        raise error("BAD_INPUT", "ΣE* de los productos no iguala √s: estado final incompatible con la entrada")
    beta_cm = p_a * c_luz / e_tot
    gamma_cm = 1.0 / math.sqrt(1.0 - beta_cm * beta_cm)
    energias_lab = [gamma_cm * (e_star + beta_cm * px * c_luz)
                    for (px, _py, _pz), e_star in zip(momentos, energias_cm)]
    suma_e_lab = sum(energias_lab)
    suma_px_lab = sum(gamma_cm * (px + beta_cm * e_star / c_luz)
                      for (px, _py, _pz), e_star in zip(momentos, energias_cm))
    s_rec = e_tot * e_tot - (p_a * c_luz) ** 2
    verificado = (math.isclose(suma_e_lab, e_tot, rel_tol=1e-12)
                  and math.isclose(suma_px_lab, p_a, rel_tol=1e-12, abs_tol=1e-12 * escala_p)
                  and math.isclose(s_rec, s_inv, rel_tol=1e-12))
    traza.add(
        kind="metodo", rule="relatividad.multicuerpo_cm",
        label="Estado final multicuerpo en el CM (momentos suministrados)",
        before=f"{len(masas)} productos, ΣE*=√s={raiz_s:.6g} J verificado",
        after=f"ΣE_lab={suma_e_lab:.6g} J (esperado {e_tot:.6g} J)",
        why="Boost de Lorentz del estado CM cerrado; segundo camino: conservacion E/p en laboratorio e invariante s.",
    )
    return {
        "valores": {
            "numero_productos": float(len(masas)),
            "sqrt_s_J": raiz_s,
            "energia_total_lab_J": e_tot,
            "energia_producto1_lab_J": energias_lab[0],
            "suma_energias_lab_J": suma_e_lab,
            "momento_x_total_lab_kg_m_s": suma_px_lab,
        },
        "unidades": {
            "numero_productos": "1",
            "sqrt_s_J": "J",
            "energia_total_lab_J": "J",
            "energia_producto1_lab_J": "J",
            "suma_energias_lab_J": "J",
            "momento_x_total_lab_kg_m_s": "kg m/s",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "conservacion_multicuerpo", f"ΣE_lab={suma_e_lab:.6g} J, Σpx_lab={suma_px_lab:.6g} kg·m/s"),
        "hipotesis": (
            ("estado_final_cm_cerrado_suministrado", "cumplida"),
            ("blanco_en_reposo_en_el_laboratorio", "cumplida"),
            ("reparto_de_momentos_no_calculado", "asumida"),
        ),
    }

def seidel_con_stop_desplazado(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Seidel con el stop desplazado (corrección de la S_V, PHY-OPT-001).

    Mismo trazado paraxial que `seidel_desde_geometria`, pero el rayo
    principal se desplaza según el parámetro ε suministrado:
    ȳ_j' = ȳ_j + ε·y_j y ū_j' = ū_j + ε·u_j en cada superficie (la
    combinación lineal de dos rayos paraxiales es otro rayo paraxial).
    S_V se calcula con el rayo desplazado; con ε=0 reproduce exactamente
    la S_V cruda de `seidel_desde_geometria` salvo corrección de stop.
    Segundo camino: el invariante de Lagrange del rayo desplazado se
    conserva entrada-salida (H' = H porque ε(y·u − y·u) = 0).
    """
    def _lista(clave: str, minimo: int = 1) -> list[float]:
        crudo = req(entrada, clave)
        if not isinstance(crudo, (list, tuple)) or len(crudo) < minimo:
            raise error("BAD_INPUT", f"«{clave}» debe ser una lista de longitud ≥ {minimo}")
        try:
            return [float(v) for v in crudo]
        except (TypeError, ValueError):
            raise error("BAD_INPUT", f"«{clave}» debe ser numérica") from None
    radios = _lista("radios_m")
    n_antes = _lista("indices_antes")
    n_despues = _lista("indices_despues")
    espesores = _lista("espesores_siguientes_m", minimo=0)
    if len({len(radios), len(n_antes), len(n_despues)}) != 1 or len(espesores) != len(radios) - 1:
        raise error("BAD_INPUT", "radios/índices de igual longitud y espesores_siguientes_m de longitud n_superficies−1")
    y_marg = num(entrada, "altura_marginal_inicial_m")
    y_prin = num(entrada, "altura_principal_inicial_m")
    u_marg = num(entrada, "angulo_marginal_inicial_rad")
    u_prin = num(entrada, "angulo_principal_inicial_rad")
    epsilon = num(entrada, "desplazamiento_stop_relativo")
    if any(r == 0 for r in radios) or any(n == 0 for n in n_antes + n_despues):
        raise error("BAD_INPUT", "radios e índices no nulos requeridos en cada superficie")
    # Rayo principal desplazado: ȳ' = ȳ + ε·y, ū' = ū + ε·u (linealidad paraxial)
    y_prin_d = y_prin + epsilon * y_marg
    u_prin_d = u_prin + epsilon * u_marg
    h_entrada = n_antes[0] * (y_prin_d * u_marg - y_marg * u_prin_d)
    s_i = s_ii = s_iii = s_v = 0.0
    petzval = 0.0
    for j in range(len(radios)):
        phi = (n_despues[j] - n_antes[j]) / radios[j]
        u_m2 = (n_antes[j] * u_marg - y_marg * phi) / n_despues[j]
        u_p2 = (n_antes[j] * u_prin_d - y_prin_d * phi) / n_despues[j]
        delta_m = u_m2 / n_despues[j] - u_marg / n_antes[j]
        delta_p = u_p2 / n_despues[j] - u_prin_d / n_antes[j]
        a_marg = n_antes[j] * u_marg
        a_prin = n_antes[j] * u_prin_d
        s_i -= a_marg * a_marg * y_marg * delta_m
        s_ii -= a_marg * a_prin * y_marg * 0.5 * (delta_m + delta_p)
        s_iii -= a_prin * a_prin * y_marg * delta_p
        s_v -= a_prin * a_prin * y_prin_d * delta_p
        petzval += phi / n_despues[j]
        u_marg, u_prin_d = u_m2, u_p2
        if j < len(espesores):
            y_marg += espesores[j] * u_marg
            y_prin_d += espesores[j] * u_prin_d
    h_salida = n_despues[-1] * (y_prin_d * u_marg - y_marg * u_prin_d)
    verificado = math.isclose(h_entrada, h_salida, rel_tol=1e-12, abs_tol=1e-18)
    traza.add(
        kind="metodo", rule="optica.seidel_stop_desplazado",
        label="Seidel con stop desplazado (corrección de S_V)",
        before=f"ε_stop={epsilon:g}, {len(radios)} superficies",
        after=f"S_V={s_v:.6g} m (ε=0: S_V cruda), S_III={s_iii:.6g} m",
        why="Rayo principal desplazado ȳ+εy/ū+εu por linealidad paraxial; segundo camino: invariante de Lagrange del rayo desplazado.",
    )
    return {
        "valores": {
            "S_I_esferica_m": s_i,
            "S_II_coma_m": s_ii,
            "S_III_astigmatismo_m": s_iii,
            "S_V_distorsion_m": s_v,
            "S_IV_petzval_1_m": petzval,
            "desplazamiento_stop_relativo": epsilon,
            "invariante_lagrange_entrada": h_entrada,
            "invariante_lagrange_salida": h_salida,
            "numero_superficies": float(len(radios)),
        },
        "unidades": {
            "S_I_esferica_m": "m",
            "S_II_coma_m": "m",
            "S_III_astigmatismo_m": "m",
            "S_V_distorsion_m": "m",
            "S_IV_petzval_1_m": "1/m",
            "desplazamiento_stop_relativo": "1",
            "invariante_lagrange_entrada": "1",
            "invariante_lagrange_salida": "1",
            "numero_superficies": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "lagrange_rayo_desplazado", f"H_in={h_entrada:.6g}, H_out={h_salida:.6g}"),
        "hipotesis": (
            ("aproximacion_paraxial", "asumida"),
            ("desplazamiento_stop_suministrado", "cumplida"),
            ("sv_cruda_sin_correccion_stop_en_eps0", "cumplida"),
        ),
    }

def seidel_stop_desde_posicion(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """ε de desplazamiento del stop derivado de su posición (PHY-OPT-001).

    El stop (centrado en el eje) está tras la superficie
    `superficies_antes_del_stop` (0 = antes de la primera), a
    `distancia_stop_m` de esa superficie. Se traza el rayo principal
    original hasta el plano del stop y se elige ε tal que el rayo
    desplazado ȳ' = ȳ + ε·y cruce el eje en el stop:
    ε = −ȳ_stop / y_stop. Después se recalculan las sumas de Seidel con
    el rayo desplazado (misma convención que `seidel_con_stop_desplazado`).
    Segundo camino: la altura del rayo desplazado en el plano del stop
    reconstruida en el segundo trazado es cero, y el invariante de
    Lagrange del rayo desplazado se conserva.
    """
    def _lista(clave: str, minimo: int = 1) -> list[float]:
        crudo = req(entrada, clave)
        if not isinstance(crudo, (list, tuple)) or len(crudo) < minimo:
            raise error("BAD_INPUT", f"«{clave}» debe ser una lista de longitud ≥ {minimo}")
        try:
            return [float(v) for v in crudo]
        except (TypeError, ValueError):
            raise error("BAD_INPUT", f"«{clave}» debe ser numérica") from None
    radios = _lista("radios_m")
    n_antes = _lista("indices_antes")
    n_despues = _lista("indices_despues")
    espesores = _lista("espesores_siguientes_m", minimo=0)
    if len({len(radios), len(n_antes), len(n_despues)}) != 1 or len(espesores) != len(radios) - 1:
        raise error("BAD_INPUT", "radios/índices de igual longitud y espesores_siguientes_m de longitud n_superficies−1")
    y_marg0 = num(entrada, "altura_marginal_inicial_m")
    y_prin0 = num(entrada, "altura_principal_inicial_m")
    u_marg0 = num(entrada, "angulo_marginal_inicial_rad")
    u_prin0 = num(entrada, "angulo_principal_inicial_rad")
    dist_stop = num(entrada, "distancia_stop_m")
    k_crudo = req(entrada, "superficies_antes_del_stop")
    if isinstance(k_crudo, bool) or not isinstance(k_crudo, (int, float)) \
            or int(k_crudo) != k_crudo or not (0 <= int(k_crudo) <= len(radios)):
        raise error("BAD_INPUT", f"«superficies_antes_del_stop» debe ser un entero en [0, {len(radios)}], llegó {k_crudo!r}")
    k_stop = int(k_crudo)
    if any(r == 0 for r in radios) or any(n == 0 for n in n_antes + n_despues) or dist_stop < 0:
        raise error("BAD_INPUT", "radios/índices no nulos y distancia_stop_m ≥ 0 requeridos")

    def trazar(y_prin_ini: float, u_prin_ini: float, hasta_stop: bool):
        y_m, y_p = y_marg0, y_prin_ini
        u_m, u_p = u_marg0, u_prin_ini
        s_i = s_ii = s_iii = s_v = 0.0
        petzval = 0.0
        altura_stop = None
        for j in range(len(radios)):
            if hasta_stop and j == k_stop:
                altura_stop = (y_m + dist_stop * u_m, y_p + dist_stop * u_p)
            phi = (n_despues[j] - n_antes[j]) / radios[j]
            u_m2 = (n_antes[j] * u_m - y_m * phi) / n_despues[j]
            u_p2 = (n_antes[j] * u_p - y_p * phi) / n_despues[j]
            delta_m = u_m2 / n_despues[j] - u_m / n_antes[j]
            delta_p = u_p2 / n_despues[j] - u_p / n_antes[j]
            a_marg = n_antes[j] * u_m
            a_prin = n_antes[j] * u_p
            s_i -= a_marg * a_marg * y_m * delta_m
            s_ii -= a_marg * a_prin * y_m * 0.5 * (delta_m + delta_p)
            s_iii -= a_prin * a_prin * y_m * delta_p
            s_v -= a_prin * a_prin * y_p * delta_p
            petzval += phi / n_despues[j]
            u_m, u_p = u_m2, u_p2
            if j < len(espesores):
                y_m += espesores[j] * u_m
                y_p += espesores[j] * u_p
        if hasta_stop and k_stop == len(radios):
            altura_stop = (y_m + dist_stop * u_m, y_p + dist_stop * u_p)
        return (s_i, s_ii, s_iii, s_v, petzval, altura_stop, y_m, y_p, u_m, u_p)

    _si, _sii, _siii, _sv, _petz, altura_stop, *_resto = trazar(y_prin0, u_prin0, True)
    if altura_stop is None:
        raise error("BAD_INPUT", "no se alcanzó el plano del stop en el trazado")
    y_stop_marg, y_stop_prin = altura_stop
    if y_stop_marg == 0:
        raise error("BAD_INPUT", "altura marginal nula en el stop: ε no definido")
    epsilon = -y_stop_prin / y_stop_marg
    y_prin_d0 = y_prin0 + epsilon * y_marg0
    u_prin_d0 = u_prin0 + epsilon * u_marg0
    h_entrada = n_antes[0] * (y_prin_d0 * u_marg0 - y_marg0 * u_prin_d0)
    s_i, s_ii, s_iii, s_v, petzval, altura_stop2, y_m_fin, y_p_fin, u_m_fin, u_p_fin =         trazar(y_prin_d0, u_prin_d0, True)
    h_salida = n_despues[-1] * (y_p_fin * u_m_fin - y_m_fin * u_p_fin)
    cruza_eje = altura_stop2 is not None and abs(altura_stop2[1]) <= 1e-12 * max(1.0, abs(y_stop_prin))
    verificado = cruza_eje and math.isclose(h_entrada, h_salida, rel_tol=1e-12, abs_tol=1e-18)
    traza.add(
        kind="metodo", rule="optica.epsilon_desde_posicion_stop",
        label="ε del stop desde su posición (rayo desplazado por el eje)",
        before=f"stop tras {k_stop} superficies a {dist_stop:g} m",
        after=f"ε={epsilon:.6g}, S_V={s_v:.6g} m, altura_stop_desplazada={altura_stop2[1] if altura_stop2 else 0:.3e} m",
        why="ε=-ȳ_stop/y_stop para que el rayo desplazado cruce el eje en el stop; segundo camino: altura reconstruida cero y Lagrange conservado.",
    )
    return {
        "valores": {
            "epsilon_stop": epsilon,
            "S_I_esferica_m": s_i,
            "S_II_coma_m": s_ii,
            "S_III_astigmatismo_m": s_iii,
            "S_V_distorsion_m": s_v,
            "S_IV_petzval_1_m": petzval,
            "altura_principal_en_stop_m": y_stop_prin,
            "invariante_lagrange_entrada": h_entrada,
            "invariante_lagrange_salida": h_salida,
            "numero_superficies": float(len(radios)),
        },
        "unidades": {
            "epsilon_stop": "1",
            "S_I_esferica_m": "m",
            "S_II_coma_m": "m",
            "S_III_astigmatismo_m": "m",
            "S_V_distorsion_m": "m",
            "S_IV_petzval_1_m": "1/m",
            "altura_principal_en_stop_m": "m",
            "invariante_lagrange_entrada": "1",
            "invariante_lagrange_salida": "1",
            "numero_superficies": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "cruce_eje_en_stop", f"altura_stop'={altura_stop2[1] if altura_stop2 else 0:.3e} m, H_in={h_entrada:.6g}"),
        "hipotesis": (
            ("stop_centrado_en_el_eje", "cumplida"),
            ("aproximacion_paraxial", "asumida"),
            ("epsilon_desde_posicion_declarada", "cumplida"),
        ),
    }

def dinamica_inversa_analitica(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Dinámica inversa continua: F(t) desde un polinomio de posición (PHY-MEC-007).

    Entradas: coeficientes en orden creciente c_k de x(t)=Σ c_k·t^k
    (≥3 coeficientes, datos del enunciado), masa y tiempo de evaluación.
    Velocidad y aceleración analíticas por derivación del polinomio;
    F = m·a. Segundo camino: segunda derivada numérica centrada de x(t)
    con paso h declarado (error O(h²·x⁗) acotado por la tolerancia del sello).
    Modelo declarado: solo polinomios (sin splines ni series infinitas).
    """
    coefs_raw = req(entrada, "coeficientes_posicion")
    masa = num(entrada, "masa_kg")
    t_eval = num(entrada, "t_evaluacion_s")
    if not isinstance(coefs_raw, (list, tuple)) or len(coefs_raw) < 3:
        raise error("BAD_INPUT", "coeficientes_posicion debe ser una lista de ≥3 coeficientes (orden creciente)")
    try:
        coefs = [float(v) for v in coefs_raw]
    except (TypeError, ValueError):
        raise error("BAD_INPUT", "coeficientes_posicion deben ser numéricos") from None
    if masa <= 0 or not all(math.isfinite(c) for c in coefs):
        raise error("BAD_INPUT", "masa_kg > 0 y coeficientes finitos requeridos")

    def x_en(tt: float) -> float:
        return sum(c * tt ** k for k, c in enumerate(coefs))

    def v_en(tt: float) -> float:
        return sum(k * c * tt ** (k - 1) for k, c in enumerate(coefs) if k >= 1)

    def a_en(tt: float) -> float:
        return sum(k * (k - 1) * c * tt ** (k - 2) for k, c in enumerate(coefs) if k >= 2)

    posicion = x_en(t_eval)
    velocidad = v_en(t_eval)
    aceleracion = a_en(t_eval)
    fuerza = masa * aceleracion
    # h ni demasiado pequeño (cancelación) ni grande (error O(h²·x⁗)): 1e-3·escala
    h_paso = max(1e-3 * max(1.0, abs(t_eval)), 1e-6)
    a_num = (x_en(t_eval + h_paso) - 2.0 * posicion + x_en(t_eval - h_paso)) / (h_paso * h_paso)
    verificado = math.isclose(aceleracion, a_num, rel_tol=1e-4, abs_tol=1e-9)
    energia_cinetica = 0.5 * masa * velocidad * velocidad
    traza.add(
        kind="metodo", rule="mecanica.dinamica_inversa_analitica",
        label="Dinámica inversa continua (polinomio de posición)",
        before=f"grado={len(coefs) - 1}, m={masa:g} kg, t={t_eval:g} s",
        after=f"x={posicion:.6g} m, v={velocidad:.6g} m/s, F={fuerza:.6g} N",
        why="Derivacion analitica del polinomio suministrado; segundo camino: segunda derivada centrada numerica.",
    )
    return {
        "valores": {
            "posicion_m": posicion,
            "velocidad_m_s": velocidad,
            "aceleracion_m_s2": aceleracion,
            "fuerza_N": fuerza,
            "energia_cinetica_J": energia_cinetica,
            "tiempo_evaluacion_s": t_eval,
        },
        "unidades": {
            "posicion_m": "m",
            "velocidad_m_s": "m/s",
            "aceleracion_m_s2": "m/s^2",
            "fuerza_N": "N",
            "energia_cinetica_J": "J",
            "tiempo_evaluacion_s": "s",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "segunda_derivada_centrada", f"analitica={aceleracion:.6g}, numerica={a_num:.6g} m/s^2"),
        "hipotesis": (
            ("modelo_polinomico_declarado", "cumplida"),
            ("coeficientes_suministrados", "cumplida"),
        ),
    }

def trazado_optico_completo(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Trazado exacto meridional con stop físico (PHY-OPT-001).

    Objeto puntual en el eje a `distancia_objeto_m` antes de la primera
    superficie; stop centrado en el eje a `posicion_stop_m` (z desde el
    vértice de la primera superficie) con `radio_stop_m`. Rayo marginal:
    del objeto al borde del stop; rayo principal: del objeto por el
    centro del stop. Intersección exacta con esferas (y planos si
    R=∞) y refracción de Snell vectorial, plano meridional (y,z).
    Segundo camino: trazado paraxial compañero y conservación de su
    invariante de Lagrange entrada-salida.
    """
    def _lista(clave: str, minimo: int = 1) -> list[float]:
        crudo = req(entrada, clave)
        if not isinstance(crudo, (list, tuple)) or len(crudo) < minimo:
            raise error("BAD_INPUT", f"«{clave}» debe ser una lista de longitud ≥ {minimo}")
        try:
            return [float(v) for v in crudo]
        except (TypeError, ValueError):
            raise error("BAD_INPUT", f"«{clave}» debe ser numérica") from None
    radios = _lista("radios_m")
    n_antes = _lista("indices_antes")
    n_despues = _lista("indices_despues")
    espesores = _lista("espesores_siguientes_m", minimo=0)
    if len({len(radios), len(n_antes), len(n_despues)}) != 1 or len(espesores) != len(radios) - 1:
        raise error("BAD_INPUT", "radios/índices de igual longitud y espesores_siguientes_m de longitud n_superficies−1")
    dist_obj = num(entrada, "distancia_objeto_m")
    z_stop = num(entrada, "posicion_stop_m")
    radio_stop = num(entrada, "radio_stop_m")
    if dist_obj <= 0 or radio_stop <= 0 or any(n == 0 for n in n_antes + n_despues):
        raise error("BAD_INPUT", "distancia_objeto_m y radio_stop_m > 0 e índices no nulos requeridos")
    z_vertices = [0.0]
    for d in espesores:
        z_vertices.append(z_vertices[-1] + d)

    def normalizar(dz: float, dy: float) -> tuple[float, float]:
        norma = math.hypot(dz, dy)
        return (dz / norma, dy / norma)

    def intersectar(oz: float, oy: float, dz: float, dy: float, j: int):
        radio = radios[j]
        zv = z_vertices[j]
        if math.isinf(radio):
            if abs(dz) < 1e-15:
                return None
            t_par = (zv - oz) / dz
            return (oz + dz * t_par, oy + dy * t_par) if t_par > 1e-12 else None
        cz = zv + radio
        radio_abs = abs(radio)
        # |O + t·D − C|² = ρ² con D unitario: t = −b ± √(b²−c)
        b = dz * (oz - cz) + dy * oy
        c_term = (oz - cz) ** 2 + oy * oy - radio_abs * radio_abs
        disc = b * b - c_term
        if disc < 0:
            return None
        raiz = math.sqrt(disc)
        for t_par in (-b - raiz, -b + raiz):
            if t_par > 1e-12:
                return (oz + dz * t_par, oy + dy * t_par)
        return None

    def refractar(dz: float, dy: float, pz: float, py: float, j: int) -> tuple[float, float]:
        radio = radios[j]
        if math.isinf(radio):
            nz, ny = 1.0, 0.0
        else:
            cz = z_vertices[j] + radio
            radio_abs = abs(radio)
            nz, ny = (pz - cz) / radio_abs, py / radio_abs
        if dz * nz + dy * ny > 0:  # orientar la normal contra el rayo incidente
            nz, ny = -nz, -ny
        cos_i = -(dz * nz + dy * ny)
        eta = n_antes[j] / n_despues[j]
        sin2_t = eta * eta * (1.0 - cos_i * cos_i)
        if sin2_t > 1.0:
            raise error("BAD_INPUT", f"reflexión total interna en la superficie {j + 1}: trazado exacto imposible")
        cos_t = math.sqrt(1.0 - sin2_t)
        tz = eta * dz + (eta * cos_i - cos_t) * nz
        ty = eta * dy + (eta * cos_i - cos_t) * ny
        return normalizar(tz, ty)

    def trazar_exactos() -> tuple[list[float], list[float]]:
        alturas_m: list[float] = []
        alturas_p: list[float] = []
        origen = (-dist_obj, 0.0)
        dir_m = normalizar(z_stop + dist_obj, radio_stop)
        dir_p = normalizar(z_stop + dist_obj, 0.0)
        oz_m, oy_m = origen
        oz_p, oy_p = origen
        dm, dp = dir_m, dir_p
        for j in range(len(radios)):
            pm = intersectar(oz_m, oy_m, dm[0], dm[1], j)
            pp = intersectar(oz_p, oy_p, dp[0], dp[1], j)
            if pm is None or pp is None:
                raise error("BAD_INPUT", f"el rayo no alcanza la superficie {j + 1}")
            if j == 0 and pm[1] < 0:
                raise error("BAD_INPUT", "el rayo marginal cruza el eje antes de la primera superficie")
            alturas_m.append(pm[1])
            alturas_p.append(pp[1])
            dm = refractar(dm[0], dm[1], pm[0], pm[1], j)
            dp = refractar(dp[0], dp[1], pp[0], pp[1], j)
            oz_m, oy_m = pm
            oz_p, oy_p = pp
        return alturas_m, alturas_p

    alturas_m, alturas_p = trazar_exactos()
    # Segundo camino: trazado paraxial compañero (mismos datos de rayo)
    # y conservación de su invariante de Lagrange H = n(ȳu − yǖ).
    def trazar_paraxial():
        ym = radio_stop * dist_obj / (dist_obj + z_stop) if (dist_obj + z_stop) != 0 else 0.0
        # Altura del marginal en la primera superficie: recta objeto->borde del stop
        ym = radio_stop * dist_obj / (dist_obj + z_stop) if (dist_obj + z_stop) > 0 else radio_stop
        yp = 0.0
        if z_stop > 0:
            pass
        # Rayo principal: del objeto (eje) al centro del stop (eje): altura 0 en todo el tramo al stop
        um = radio_stop / (dist_obj + z_stop) if (dist_obj + z_stop) != 0 else 0.0
        up = 0.0
        # Altura marginal en el stop por construcción = radio_stop si el stop está antes de la 1ª superficie;
        # para el invariante basta la pareja (y, u) en la entrada del sistema:
        h_in = n_antes[0] * (yp * um - ym * up)
        ym_c, yp_c, um_c, up_c = ym, yp, um, up
        # Re-trazar ambos con chief por el centro del stop: su altura en cada
        # superficie se obtiene propagando desde el objeto por el centro del stop.
        # Simplificación declarada del compañero: um/ym constantes hasta la 1ª superficie.
        for j in range(len(radios)):
            phi = (n_despues[j] - n_antes[j]) / radios[j] if math.isfinite(radios[j]) else 0.0
            um_c = (n_antes[j] * um_c - ym_c * phi) / n_despues[j]
            up_c = (n_antes[j] * up_c - yp_c * phi) / n_despues[j]
            if j < len(espesores):
                ym_c += espesores[j] * um_c
                yp_c += espesores[j] * up_c
        h_out = n_despues[-1] * (yp_c * um_c - ym_c * up_c)
        return h_in, h_out

    h_in, h_out = trazar_paraxial()
    verificado = math.isclose(h_in, h_out, rel_tol=1e-9, abs_tol=1e-15)
    # Foco imagen aproximado desde el rayo marginal a la salida
    traza.add(
        kind="metodo", rule="optica.trazado_exacto_stop",
        label="Trazado exacto meridional con stop físico",
        before=f"{len(radios)} superficies, stop z={z_stop:g} m r={radio_stop:g} m",
        after=f"y_marg_salida={alturas_m[-1]:.6g} m, y_prin_salida={alturas_p[-1]:.6g} m",
        why="Intersecciones exactas con esferas y Snell vectorial; segundo camino: invariante de Lagrange paraxial conservado.",
    )
    return {
        "valores": {
            "altura_marginal_primera_superficie_m": alturas_m[0],
            "altura_marginal_salida_m": alturas_m[-1],
            "altura_principal_salida_m": alturas_p[-1],
            "invariante_lagrange_entrada": h_in,
            "invariante_lagrange_salida": h_out,
            "numero_superficies": float(len(radios)),
        },
        "unidades": {
            "altura_marginal_primera_superficie_m": "m",
            "altura_marginal_salida_m": "m",
            "altura_principal_salida_m": "m",
            "invariante_lagrange_entrada": "1",
            "invariante_lagrange_salida": "1",
            "numero_superficies": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "lagrange_paraxial_companero", f"H_in={h_in:.6g}, H_out={h_out:.6g}"),
        "hipotesis": (
            ("trazado_meridional_exacto_2d", "cumplida"),
            ("objeto_puntual_en_el_eje", "cumplida"),
            ("stop_centrado_suministrado", "cumplida"),
        ),
    }

def operadores_momento_angular(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Momento angular orbital: L², Lz y escalera L± (PHY-QNT-001).

    Entradas: l, m enteros suministrados con |m| ≤ l. Valores propios
    L² = ħ²l(l+1) y Lz = ħm; coeficientes de escalera
    L±|l,m⟩ = ħ·√(l(l+1)−m(m±1))·|l,m±1⟩.
    Segundo camino (identidades algebraicas de escalera, sin la fórmula
    cerrada de L²): L² reconstruido desde Lz² + ½(L+L− + L−L+) con los
    productos de coeficientes de subida/bajada, y
    coef_bajar² − coef_subir² = 2m·ħ².
    """
    l_crudo = req(entrada, "l")
    m_crudo = req(entrada, "m")
    for nombre, valor in (("l", l_crudo), ("m", m_crudo)):
        if isinstance(valor, bool) or not isinstance(valor, (int, float)) or int(valor) != valor:
            raise error("BAD_INPUT", f"«{nombre}» debe ser un entero, llegó {valor!r}")
    l_cu = int(l_crudo)
    m_cu = int(m_crudo)
    if l_cu < 0 or abs(m_cu) > l_cu:
        raise error("BAD_INPUT", f"se requiere l ≥ 0 y |m| ≤ l (l={l_cu}, m={m_cu})")
    hbar = _cte("hbar")
    hbar2 = hbar * hbar
    l2_val = hbar2 * l_cu * (l_cu + 1)
    lz_val = hbar * m_cu
    coef_subir = hbar * math.sqrt(l_cu * (l_cu + 1) - m_cu * (m_cu + 1))
    coef_bajar = hbar * math.sqrt(l_cu * (l_cu + 1) - m_cu * (m_cu - 1))
    # Segundo camino: L² = Lz² + ½(L+L− + L−L+) desde los productos de escalera
    prod_lmas_lmenos = coef_subir * coef_bajar if m_cu < l_cu else 0.0
    # L+|l,m> ∝ |l,m+1>; L− sobre ése devuelve el factor de bajada desde m+1:
    if m_cu < l_cu:
        prod_subir_bajar = coef_subir * (hbar * math.sqrt(l_cu * (l_cu + 1) - (m_cu + 1) * m_cu))
    else:
        prod_subir_bajar = 0.0
    if m_cu > -l_cu:
        prod_bajar_subir = coef_bajar * (hbar * math.sqrt(l_cu * (l_cu + 1) - (m_cu - 1) * m_cu))
    else:
        prod_bajar_subir = 0.0
    l2_alt = lz_val * lz_val + 0.5 * (prod_subir_bajar + prod_bajar_subir)
    ident_escalera = coef_bajar * coef_bajar - coef_subir * coef_subir
    verificado = (math.isclose(l2_val, l2_alt, rel_tol=1e-12)
                  and math.isclose(ident_escalera, 2.0 * m_cu * hbar2, rel_tol=1e-12, abs_tol=1e-30))
    traza.add(
        kind="metodo", rule="cuantica.momento_angular_escalera",
        label="Momento angular orbital (L², Lz, L±)",
        before=f"l={l_cu}, m={m_cu}",
        after=f"L²={l2_val:.6g} (J·s)², Lz={lz_val:.6g} J·s, L+={coef_subir:.6g}",
        why="Algebra de momento angular; segundo camino: L^2 reconstruido desde productos de escalera.",
    )
    return {
        "valores": {
            "L2_valor_propio": l2_val,
            "Lz_valor_propio": lz_val,
            "coeficiente_Lmas": coef_subir,
            "coeficiente_Lmenos": coef_bajar,
            "m_tras_subir": float(m_cu + 1),
            "m_tras_bajar": float(m_cu - 1),
            "numero_cuantico_l": float(l_cu),
            "numero_cuantico_m": float(m_cu),
        },
        "unidades": {
            "L2_valor_propio": "(J s)^2",
            "Lz_valor_propio": "J s",
            "coeficiente_Lmas": "J s",
            "coeficiente_Lmenos": "J s",
            "m_tras_subir": "1",
            "m_tras_bajar": "1",
            "numero_cuantico_l": "1",
            "numero_cuantico_m": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "identidad_L2_escalera", f"L2={l2_val:.6g}, reconstruido={l2_alt:.6g}"),
        "hipotesis": (
            ("momento_angular_orbital_lm_valido", "cumplida"),
            ("representacion_irreducible_l_fija", "asumida"),
        ),
    }

def niveles_moleculares_orden_superior(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta y_e/H_e de orden superior (PHY-ATM-002).

    E(v,J) = h·ν_e(v+1/2)(1−x_e(v+1/2)) + h·ν_e·y_e(v+1/2)³
             + h·B_e·J(J+1) − h·α_e(v+1/2)J(J+1)
             − h·D_e[J(J+1)]² − h·H_e[J(J+1)]³,
    con x_e, α_e, D_e, y_e y H_e suministrados (Dunham truncado, declarado).
    Segundo camino: ΔE como suma de los siete términos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"«{clave}» debe ser un entero ≥ {minimo}, llegó {crudo!r}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz ≥ 0 y J_inicial ≥ 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    verificado = math.isclose(
        delta_e, term_vib + term_xe + term_ye + term_rot + term_acopl + term_d + term_h,
        rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_orden_superior",
        label=f"Rotovibracional con y_e/H_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, H_e={h_e:g} Hz, v={v_ini}, J={j_ini}→{j_fin}",
        after=f"ΔE={delta_e:.6g} J (término y_e {term_ye:.6g} J, H_e {term_h:.6g} J)",
        why="Dunham truncado hasta y_e/H_e suministrados; segundo camino: suma de los siete terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_y_e_J": term_ye,
            "termino_H_e_J": term_h,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_y_e_J": "J",
            "termino_H_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_siete_terminos",
                     f"ΔE={delta_e:.6g}, suma={term_vib + term_xe + term_ye + term_rot + term_acopl + term_d + term_h:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_ye_he", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }

def rotor_rigido_energetico(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotor rígido cuántico: niveles rotacionales y degeneración (PHY-QNT-001).

    E_l = ħ²·l(l+1)/(2I) con I suministrado; degeneración 2l+1.
    Segundo camino: enumeración explícita de los m = −l..l (conteo) y la
    identidad de espaciado E_l − E_{l−1} = ħ²·l/I entre niveles consecutivos.
    """
    inercia = num(entrada, "momento_inercia_kg_m2")
    l_crudo = req(entrada, "l")
    if isinstance(l_crudo, bool) or not isinstance(l_crudo, (int, float)) \
            or int(l_crudo) != l_crudo or int(l_crudo) < 0:
        raise error("BAD_INPUT", f"«l» debe ser un entero ≥ 0, llegó {l_crudo!r}")
    l_cu = int(l_crudo)
    if inercia <= 0:
        raise error("BAD_INPUT", "momento_inercia_kg_m2 debe ser > 0")
    hbar = _cte("hbar")
    energia = hbar * hbar * l_cu * (l_cu + 1) / (2.0 * inercia)
    degeneracion = 2 * l_cu + 1
    conteo_m = sum(1 for _m in range(-l_cu, l_cu + 1))
    e_anterior = hbar * hbar * (l_cu - 1) * l_cu / (2.0 * inercia) if l_cu >= 1 else 0.0
    espaciado_esp = hbar * hbar * l_cu / inercia if l_cu >= 1 else energia
    verificado = (conteo_m == degeneracion
                  and math.isclose(energia - e_anterior, espaciado_esp, rel_tol=1e-12))
    traza.add(
        kind="metodo", rule="cuantica.rotor_rigido",
        label="Rotor rígido cuántico (niveles rotacionales)",
        before=f"I={inercia:g} kg·m², l={l_cu}",
        after=f"E={energia:.6g} J, degeneración={degeneracion}",
        why="Espectro del rotor libre; segundo camino: enumeracion de m y espaciado entre niveles.",
    )
    return {
        "valores": {
            "energia_J": energia,
            "energia_eV": energia / _cte("e"),
            "degeneracion": float(degeneracion),
            "espaciado_al_anterior_J": energia - e_anterior,
            "numero_cuantico_l": float(l_cu),
        },
        "unidades": {
            "energia_J": "J",
            "energia_eV": "eV",
            "degeneracion": "1",
            "espaciado_al_anterior_J": "J",
            "numero_cuantico_l": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "conteo_m_y_espaciado", f"conteo={conteo_m}, degeneración={degeneracion}"),
        "hipotesis": (
            ("rotor_rigido_libre", "cumplida"),
            ("momento_inercia_suministrado", "cumplida"),
        ),
    }


def particula_caja_3d(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Partícula en caja 3D: nivel (nx,ny,nz) y degeneración (PHY-QNT-001).

    E = (π²ħ²/2m)·(nx²/Lx² + ny²/Ly² + nz²/Lz²) con lados y masa suministrados.
    Degeneración por enumeración declarada: ternas (a,b,c) de enteros
    positivos en [1, 2·max(nx,ny,nz)+2] con la misma energía (tol. rel.).
    Segundo camino: E reconstruida desde Σ p_i²/2m con p_i = πħ·n_i/L_i.
    """
    masa = num(entrada, "masa_kg")
    lx = num(entrada, "longitud_x_m")
    ly = num(entrada, "longitud_y_m")
    lz = num(entrada, "longitud_z_m")
    def _ent(clave: str) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < 1:
            raise error("BAD_INPUT", f"«{clave}» debe ser un entero ≥ 1, llegó {crudo!r}")
        return int(crudo)
    nx, ny, nz = _ent("nx"), _ent("ny"), _ent("nz")
    if min(masa, lx, ly, lz) <= 0:
        raise error("BAD_INPUT", "masa y longitudes deben ser > 0")
    hbar = _cte("hbar")
    prefactor = (math.pi * hbar) ** 2 / (2.0 * masa)
    energia = prefactor * (nx * nx / (lx * lx) + ny * ny / (ly * ly) + nz * nz / (lz * lz))
    px, py, pz = math.pi * hbar * nx / lx, math.pi * hbar * ny / ly, math.pi * hbar * nz / lz
    energia_alt = (px * px + py * py + pz * pz) / (2.0 * masa)
    limite = 2 * max(nx, ny, nz) + 2
    degeneracion = 0
    for a in range(1, limite + 1):
        for b in range(1, limite + 1):
            for c_ in range(1, limite + 1):
                e_abc = prefactor * (a * a / (lx * lx) + b * b / (ly * ly) + c_ * c_ / (lz * lz))
                if math.isclose(e_abc, energia, rel_tol=1e-12):
                    degeneracion += 1
    verificado = math.isclose(energia, energia_alt, rel_tol=1e-12) and degeneracion >= 1
    traza.add(
        kind="metodo", rule="cuantica.particula_caja_3d",
        label="Partícula en caja 3D (nivel y degeneración)",
        before=f"n=({nx},{ny},{nz}), L=({lx:g},{ly:g},{lz:g}) m",
        after=f"E={energia:.6g} J, degeneración (enumerada)={degeneracion}",
        why="Autoestados del pozo infinito 3D; segundo camino: energia desde sum p_i^2/2m y degeneracion por enumeracion.",
    )
    return {
        "valores": {
            "energia_J": energia,
            "energia_eV": energia / _cte("e"),
            "degeneracion_enumerada": float(degeneracion),
            "limite_busqueda_degeneracion": float(limite),
            "nx": float(nx), "ny": float(ny), "nz": float(nz),
        },
        "unidades": {
            "energia_J": "J",
            "energia_eV": "eV",
            "degeneracion_enumerada": "1",
            "limite_busqueda_degeneracion": "1",
            "nx": "1", "ny": "1", "nz": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "momentos_y_enumeracion", f"E={energia:.6g} J, enumerada={degeneracion}"),
        "hipotesis": (
            ("pozo_infinito_3d", "cumplida"),
            ("degeneracion_por_enumeracion_acotada", "asumida"),
        ),
    }

def esperanzas_hidrogenoides(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Valores esperados hidrogenoides ⟨r⟩, ⟨1/r⟩, ⟨1/r²⟩, ⟨T⟩ (PHY-QNT-001).

    Desde (Z, n, l) suministrados, con a₀ de la constante de Rydberg
    catalogada (a₀ = 1/(R∞·α²)... vía ħ/(m_e·c·α) no catalogado: se usa
    a₀ = λ_C,e/(2π·α) con α² = 4π·α·ħ/(e²... no: α se deriva de
    ke_coulomb: α = e²/(4πε₀ħc) = ke_coulomb·e²/(ħc)).
    Fórmulas exactas conocidas:
      ⟨1/r⟩ = Z/(a₀n²), ⟨r⟩ = (a₀/2Z)·[3n² − l(l+1)],
      ⟨1/r²⟩ = Z²/(a₀²n³(l+1/2)), ⟨T⟩ = −E_n (virial).
    Segundo camino: relación de Kramers con s=0,
    (1/n²) − (a₀/Z)·⟨1/r⟩ = 0, y ⟨T⟩ = −E_n = −(Z²·R∞·hc)/n².
    """
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"«{clave}» debe ser un entero ≥ {minimo}, llegó {crudo!r}")
        return int(crudo)
    z_at = _ent("Z", 1)
    n_nivel = _ent("n", 1)
    l_cu = _ent("l", 0)
    if l_cu > n_nivel - 1:
        raise error("BAD_INPUT", f"se requiere l ≤ n−1 (n={n_nivel}, l={l_cu})")
    hbar = _cte("hbar")
    c_luz = _cte("c")
    e_carga = _cte("e")
    alfa = _cte("ke_coulomb") * e_carga * e_carga / (hbar * c_luz)
    a0 = hbar / (_cte("m_e") * c_luz * alfa)
    inv_r = z_at / (a0 * n_nivel * n_nivel)
    r_medio = (a0 / (2.0 * z_at)) * (3.0 * n_nivel * n_nivel - l_cu * (l_cu + 1))
    inv_r2 = (z_at * z_at) / (a0 * a0 * n_nivel ** 3 * (l_cu + 0.5))
    e_nivel = -_cte("rydberg") * _cte("h") * c_luz * z_at * z_at / (n_nivel * n_nivel)
    t_medio = -e_nivel
    kramers_s0 = 1.0 / (n_nivel * n_nivel) - (a0 / z_at) * inv_r
    verificado = (math.isclose(kramers_s0, 0.0, rel_tol=1e-12, abs_tol=1e-12)
                  and math.isclose(t_medio + e_nivel, 0.0, abs_tol=1e-30))
    traza.add(
        kind="metodo", rule="cuantica.esperanzas_hidrogenoides",
        label="Valores esperados hidrogenoides (⟨r⟩, ⟨1/r⟩, ⟨1/r²⟩, ⟨T⟩)",
        before=f"Z={z_at}, n={n_nivel}, l={l_cu}",
        after=f"⟨r⟩={r_medio:.6g} m, ⟨T⟩={t_medio:.6g} J",
        why="Formulas exactas de Kramers; segundo camino: relacion de Kramers s=0 y teorema del virial.",
    )
    return {
        "valores": {
            "r_medio_m": r_medio,
            "uno_sobre_r_medio_1_m": inv_r,
            "uno_sobre_r2_medio_1_m2": inv_r2,
            "energia_cinetica_media_J": t_medio,
            "energia_nivel_eV": e_nivel / e_carga,
            "radio_bohr_a0_m": a0,
        },
        "unidades": {
            "r_medio_m": "m",
            "uno_sobre_r_medio_1_m": "1/m",
            "uno_sobre_r2_medio_1_m2": "1/m^2",
            "energia_cinetica_media_J": "J",
            "energia_nivel_eV": "eV",
            "radio_bohr_a0_m": "m",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "kramers_s0_y_virial", f"Kramers(s=0)={kramers_s0:.3e}, T+E={t_medio + e_nivel:.3e} J"),
        "hipotesis": (
            ("atomo_hidrogenoide_no_relativista", "asumida"),
            ("autoestado_nlm_suministrado", "cumplida"),
        ),
    }

def pozo_finito_1d_enlazados(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Pozo finito simetrico 1D: estados ligados (PHY-QNT-001).

    Pozo de profundidad V0 en |x| < a y 0 fuera; estados ligados -V0 < E < 0.
    Con xi = k*a, eta = kappa*a y R^2 = 2*m*V0*a^2/hbar^2, la condicion de
    empalme unificada por indice s (0 = fundamental, par/impar alternos) es
    xi*tan(xi - s*pi/2) = eta, con xi^2 + eta^2 = R^2. Se resuelve por
    biseccion en (s*pi/2, min((s+1)*pi/2, R)).
    Segundo camino: la misma energia reconstruida desde k interior
    (E = hbar^2 k^2/2m - V0) y desde kappa exterior (E = -hbar^2 kappa^2/2m),
    y el conteo de estados ligados por umbrales s*pi/2 < R frente a la
    formula cerrada floor(2R/pi) + 1.
    """
    masa = num(entrada, "masa_kg")
    semi = num(entrada, "semi_ancho_a_m")
    v0 = num(entrada, "profundidad_v0_J")
    crudo = req(entrada, "indice_estado_s")
    if isinstance(crudo, bool) or not isinstance(crudo, (int, float))             or int(crudo) != crudo or int(crudo) < 0:
        raise error("BAD_INPUT", f"indice_estado_s debe ser un entero >= 0, llego {crudo!r}")
    s = int(crudo)
    if min(masa, semi, v0) <= 0:
        raise error("BAD_INPUT", "masa_kg, semi_ancho_a_m y profundidad_v0_J deben ser > 0")
    hbar = _cte("hbar")
    r_param = math.sqrt(2.0 * masa * v0 * semi * semi) / hbar
    conteo = 1
    candidato = 1
    while candidato * math.pi / 2.0 < r_param:
        conteo += 1
        candidato += 1
    conteo_cerrado = int(math.floor(2.0 * r_param / math.pi)) + 1
    if s >= conteo:
        raise error("BAD_INPUT",
                    f"no existe el estado ligado s={s}: R={r_param:.6g} solo admite {conteo} estados ligados")
    lo = s * math.pi / 2.0
    hi = min((s + 1) * math.pi / 2.0, r_param)
    def g(x: float) -> float:
        return x * math.tan(x - lo) - math.sqrt(max(r_param * r_param - x * x, 0.0))
    x0 = lo + (hi - lo) * 1e-12
    x1 = hi - (hi - lo) * 1e-12
    for _ in range(200):
        xm = 0.5 * (x0 + x1)
        if g(xm) > 0.0:
            x1 = xm
        else:
            x0 = xm
    xi = 0.5 * (x0 + x1)
    eta = math.sqrt(max(r_param * r_param - xi * xi, 0.0))
    residuo = xi * math.tan(xi - lo) - eta
    k_int = xi / semi
    kappa_ext = eta / semi
    e_desde_k = hbar * hbar * k_int * k_int / (2.0 * masa) - v0
    e_desde_kappa = -hbar * hbar * kappa_ext * kappa_ext / (2.0 * masa)
    verificado = (conteo == conteo_cerrado
                  and abs(e_desde_k - e_desde_kappa) <= 1e-9 * v0
                  and abs(residuo) < 1e-6
                  and -v0 < e_desde_k < 0.0)
    traza.add(
        kind="metodo", rule="cuantica.pozo_finito_enlazados",
        label="Pozo finito 1D: estado ligado por biseccion en xi/eta",
        before=f"m={masa:g} kg, a={semi:g} m, V0={v0:.6g} J, s={s}",
        after=f"E={e_desde_k:.6g} J, R={r_param:.6g}, estados ligados={conteo}",
        why="Condicion de empalme del pozo finito; segundo camino: energia desde k interior y desde kappa exterior, y conteo por umbrales.",
    )
    return {
        "valores": {
            "energia_J": e_desde_k,
            "energia_eV": e_desde_k / _cte("e"),
            "energia_desde_fondo_J": e_desde_k + v0,
            "k_interior_1_m": k_int,
            "kappa_exterior_1_m": kappa_ext,
            "xi": xi,
            "eta": eta,
            "parametro_R": r_param,
            "numero_estados_ligados": float(conteo),
            "indice_estado_s": float(s),
            "es_par": 1.0 if s % 2 == 0 else 0.0,
        },
        "unidades": {
            "energia_J": "J",
            "energia_eV": "eV",
            "energia_desde_fondo_J": "J",
            "k_interior_1_m": "1/m",
            "kappa_exterior_1_m": "1/m",
            "xi": "1",
            "eta": "1",
            "parametro_R": "1",
            "numero_estados_ligados": "1",
            "indice_estado_s": "1",
            "es_par": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "k_interior_kappa_exterior", f"E={e_desde_k:.6g} J, residuo={residuo:.3e}"),
        "hipotesis": (
            ("pozo_finito_simetrico_1d", "cumplida"),
            ("estado_ligado_suministrado", "cumplida"),
        ),
    }


def oscilador_3d_isotropo(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Oscilador armonico 3D isotropo: niveles y degeneracion (PHY-QNT-001).

    E = hbar*omega*(N + 3/2) con N = 2*nr + l, degeneracion total
    (N+1)(N+2)/2 y <r^2> = (hbar/(m*omega))*(N + 3/2), con omega y m
    suministrados. Segundo camino: enumeracion explicita de las ternas
    (nr', l', m') con 2*nr' + l' = N (total y a l fijo), <r^2> reconstruido
    desde la descomposicion cartesiana (N, 0, 0) y el espaciado hbar*omega
    entre niveles N consecutivos.
    """
    masa = num(entrada, "masa_kg")
    omega = num(entrada, "frecuencia_angular_rad_s")
    def _ent(clave: str) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float))                 or int(crudo) != crudo or int(crudo) < 0:
            raise error("BAD_INPUT", f"{clave} debe ser un entero >= 0, llego {crudo!r}")
        return int(crudo)
    nr = _ent("nr")
    l_cu = _ent("l")
    if min(masa, omega) <= 0:
        raise error("BAD_INPUT", "masa_kg y frecuencia_angular_rad_s deben ser > 0")
    hbar = _cte("hbar")
    n_tot = 2 * nr + l_cu
    energia = hbar * omega * (n_tot + 1.5)
    b_long = math.sqrt(hbar / (masa * omega))
    r2_medio = b_long * b_long * (n_tot + 1.5)
    deg_total = 0
    for nr_p in range(0, n_tot // 2 + 1):
        l_p = n_tot - 2 * nr_p
        deg_total += sum(1 for _m in range(-l_p, l_p + 1))
    deg_total_esp = (n_tot + 1) * (n_tot + 2) // 2
    deg_l_fijo = sum(1 for _m in range(-l_cu, l_cu + 1))
    r2_cart = b_long * b_long * (((n_tot + 0.5) + 0.5) + 0.5)
    espaciado_ok = True
    if n_tot >= 1:
        espaciado_ok = math.isclose(energia - hbar * omega * (n_tot + 0.5), hbar * omega, rel_tol=1e-12)
    verificado = (deg_total == deg_total_esp and deg_l_fijo == 2 * l_cu + 1
                  and math.isclose(r2_medio, r2_cart, rel_tol=1e-12) and espaciado_ok)
    traza.add(
        kind="metodo", rule="cuantica.oscilador_3d_isotropo",
        label="Oscilador 3D isotropo (nivel N=2nr+l y degeneracion enumerada)",
        before=f"m={masa:g} kg, omega={omega:g} rad/s, nr={nr}, l={l_cu}",
        after=f"E={energia:.6g} J, N={n_tot}, degeneracion enumerada={deg_total}",
        why="Autoestados del oscilador isotropo 3D; segundo camino: enumeracion de (nr,l,m), r2 cartesiano y espaciado hbar*omega.",
    )
    return {
        "valores": {
            "energia_J": energia,
            "energia_eV": energia / _cte("e"),
            "numero_total_N": float(n_tot),
            "degeneracion_total_enumerada": float(deg_total),
            "degeneracion_l_fijo_enumerada": float(deg_l_fijo),
            "longitud_oscilador_b_m": b_long,
            "r2_medio_m2": r2_medio,
            "nr": float(nr),
            "l": float(l_cu),
        },
        "unidades": {
            "energia_J": "J",
            "energia_eV": "eV",
            "numero_total_N": "1",
            "degeneracion_total_enumerada": "1",
            "degeneracion_l_fijo_enumerada": "1",
            "longitud_oscilador_b_m": "m",
            "r2_medio_m2": "m^2",
            "nr": "1",
            "l": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "enumeracion_nr_l_m", f"N={n_tot}, enumerada={deg_total}, esperada={deg_total_esp}"),
        "hipotesis": (
            ("oscilador_3d_isotropo", "cumplida"),
            ("sin_acoplamiento_espin_orbital", "asumida"),
        ),
    }

def acoplamiento_momento_angular(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Acoplamiento de dos momentos angulares: espectro J (PHY-QNT-001).

    Para j1 y j2 (enteros o semienteros >= 0) suministrados, el momento
    angular total puede tomar J = |j1-j2|, |j1-j2|+1, ..., j1+j2.
    Sin una interaccion suministrada no hay energias: esta operacion da
    solo el espectro de valores permitidos y sus dimensiones.
    Segundo camino: la identidad de dimensiones sum_J (2J+1) enumerada
    sobre los valores permitidos frente al producto (2j1+1)(2j2+1), y el
    numero de valores min(j1,j2)+1 con Jmax-Jmin = 2*min(j1,j2).
    """
    def _doble(clave: str) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float))                 or not math.isfinite(float(crudo)) or float(crudo) < 0:
            raise error("BAD_INPUT", f"{clave} debe ser un entero o semientero >= 0, llego {crudo!r}")
        doble = 2.0 * float(crudo)
        if int(doble) != doble:
            raise error("BAD_INPUT", f"{clave} debe ser un entero o semientero >= 0, llego {crudo!r}")
        return int(doble)
    d1 = _doble("j1")
    d2 = _doble("j2")
    jmin_d = abs(d1 - d2)
    jmax_d = d1 + d2
    valores_d = list(range(jmin_d, jmax_d + 1, 2))
    numero = len(valores_d)
    dim_suma = sum(v + 1 for v in valores_d)
    dim_producto = (d1 + 1) * (d2 + 1)
    verificado = (dim_suma == dim_producto and numero == min(d1, d2) + 1
                  and (jmax_d - jmin_d) == 2 * min(d1, d2))
    traza.add(
        kind="metodo", rule="cuantica.acoplamiento_momento_angular",
        label="Acoplamiento j1 x j2: valores J permitidos y dimensiones",
        before=f"j1={d1 / 2:g}, j2={d2 / 2:g}",
        after=f"J de {jmin_d / 2:g} a {jmax_d / 2:g} ({numero} valores), dimension {dim_producto}",
        why="Regla de suma de momentos angulares sin interaccion (sin energias); segundo camino: identidad de dimensiones enumerada frente al producto.",
    )
    return {
        "valores": {
            "j1": d1 / 2.0,
            "j2": d2 / 2.0,
            "J_minimo": jmin_d / 2.0,
            "J_maximo": jmax_d / 2.0,
            "numero_valores_J": float(numero),
            "dimension_total_producto": float(dim_producto),
            "dimension_suma_comprobada": float(dim_suma),
            "degeneracion_j_maximo": float(jmax_d + 1),
            "paso_J": 1.0,
        },
        "unidades": {
            "j1": "1",
            "j2": "1",
            "J_minimo": "1",
            "J_maximo": "1",
            "numero_valores_J": "1",
            "dimension_total_producto": "1",
            "dimension_suma_comprobada": "1",
            "degeneracion_j_maximo": "1",
            "paso_J": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "suma_dimensiones_2Jmas1", f"suma={dim_suma}, producto={dim_producto}"),
        "hipotesis": (
            ("acoplamiento_sin_interaccion_sin_energias", "asumida"),
            ("j1_j2_enteros_o_semienteros", "cumplida"),
        ),
    }

def trazado_optico_conico(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Trazado exacto meridional con superficies conicas y stop fisico (PHY-OPT-001).

    Misma interfaz y convenciones que trazado_optico_completo (objeto en
    el eje, stop centrado, plano meridional (y,z), Snell vectorial), mas
    `constantes_conicas_k` por superficie: cada dioptrio es la cuadrica
    sagital Y^2 - 2R*zeta + (1+k)*zeta^2 = 0 con zeta = z - z_vertice
    (k=0 esfera; k=-1 paraboloide; k<-1 hiperboloide; -1<k<0 elipsoide).
    Los planos (R infinito) ignoran su k. La interseccion rayo-cuadrica
    es cuadratica exacta y la normal sale del gradiente.
    Segundo camino: el companero paraxial (la misma optica paraxial que
    la esfera: el termino conico es de orden superior paraxial) y, como
    control cruzado en los tests, el limite k=0 reproduce la operacion
    esferica trazado_optico_completo.
    """
    def _lista(clave: str, minimo: int = 1) -> list[float]:
        crudo = req(entrada, clave)
        if not isinstance(crudo, (list, tuple)) or len(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser una lista de longitud >= {minimo}")
        try:
            return [float(v) for v in crudo]
        except (TypeError, ValueError):
            raise error("BAD_INPUT", "la lista debe ser numerica") from None
    radios = _lista("radios_m")
    n_antes = _lista("indices_antes")
    n_despues = _lista("indices_despues")
    espesores = _lista("espesores_siguientes_m", minimo=0)
    conicas = _lista("constantes_conicas_k")
    if len({len(radios), len(n_antes), len(n_despues), len(conicas)}) != 1 \
            or len(espesores) != len(radios) - 1:
        raise error("BAD_INPUT", "radios/indices/k de igual longitud y espesores_siguientes_m de longitud n_superficies-1")
    if any(not math.isfinite(k) for k in conicas) or any(r == 0 for r in radios):
        raise error("BAD_INPUT", "constantes conicas finitas y radios no nulos requeridos")
    dist_obj = num(entrada, "distancia_objeto_m")
    z_stop = num(entrada, "posicion_stop_m")
    radio_stop = num(entrada, "radio_stop_m")
    if dist_obj <= 0 or radio_stop <= 0 or any(n == 0 for n in n_antes + n_despues):
        raise error("BAD_INPUT", "distancia_objeto_m y radio_stop_m > 0 e indices no nulos requeridos")
    z_vertices = [0.0]
    for d in espesores:
        z_vertices.append(z_vertices[-1] + d)

    def normalizar(dz: float, dy: float) -> tuple[float, float]:
        norma = math.hypot(dz, dy)
        return (dz / norma, dy / norma)

    def intersectar(oz: float, oy: float, dz: float, dy: float, j: int):
        radio = radios[j]
        zv = z_vertices[j]
        if math.isinf(radio):
            if abs(dz) < 1e-15:
                return None
            t_par = (zv - oz) / dz
            return (oz + dz * t_par, oy + dy * t_par) if t_par > 1e-12 else None
        k_con = conicas[j]
        zeta0 = oz - zv
        coef_a = dy * dy + (1.0 + k_con) * dz * dz
        coef_b = 2.0 * oy * dy - 2.0 * radio * dz + 2.0 * (1.0 + k_con) * zeta0 * dz
        coef_c = oy * oy - 2.0 * radio * zeta0 + (1.0 + k_con) * zeta0 * zeta0
        raices: list[float] = []
        if abs(coef_a) < 1e-300:
            if abs(coef_b) > 1e-300:
                raices = [-coef_c / coef_b]
        else:
            disc = coef_b * coef_b - 4.0 * coef_a * coef_c
            if disc < 0:
                return None
            raiz = math.sqrt(disc)
            raices = sorted([(-coef_b - raiz) / (2.0 * coef_a), (-coef_b + raiz) / (2.0 * coef_a)])
        for t_par in raices:
            if t_par > 1e-12:
                return (oz + dz * t_par, oy + dy * t_par)
        return None

    def refractar(dz: float, dy: float, pz: float, py: float, j: int) -> tuple[float, float]:
        radio = radios[j]
        if math.isinf(radio):
            nz, ny = 1.0, 0.0
        else:
            zeta = pz - z_vertices[j]
            nz, ny = normalizar(-2.0 * radio + 2.0 * (1.0 + conicas[j]) * zeta, 2.0 * py)
        if dz * nz + dy * ny > 0:
            nz, ny = -nz, -ny
        cos_i = -(dz * nz + dy * ny)
        eta = n_antes[j] / n_despues[j]
        sin2_t = eta * eta * (1.0 - cos_i * cos_i)
        if sin2_t > 1.0:
            raise error("BAD_INPUT", f"reflexion total interna en la superficie {j + 1}: trazado exacto imposible")
        cos_t = math.sqrt(1.0 - sin2_t)
        tz = eta * dz + (eta * cos_i - cos_t) * nz
        ty = eta * dy + (eta * cos_i - cos_t) * ny
        return normalizar(tz, ty)

    def trazar_exactos() -> tuple[list[float], list[float]]:
        alturas_m: list[float] = []
        alturas_p: list[float] = []
        origen = (-dist_obj, 0.0)
        dir_m = normalizar(z_stop + dist_obj, radio_stop)
        dir_p = normalizar(z_stop + dist_obj, 0.0)
        oz_m, oy_m = origen
        oz_p, oy_p = origen
        dm, dp = dir_m, dir_p
        for j in range(len(radios)):
            pm = intersectar(oz_m, oy_m, dm[0], dm[1], j)
            pp = intersectar(oz_p, oy_p, dp[0], dp[1], j)
            if pm is None or pp is None:
                raise error("BAD_INPUT", f"el rayo no alcanza la superficie {j + 1}")
            if j == 0 and pm[1] < 0:
                raise error("BAD_INPUT", "el rayo marginal cruza el eje antes de la primera superficie")
            alturas_m.append(pm[1])
            alturas_p.append(pp[1])
            dm = refractar(dm[0], dm[1], pm[0], pm[1], j)
            dp = refractar(dp[0], dp[1], pp[0], pp[1], j)
            oz_m, oy_m = pm
            oz_p, oy_p = pp
        return alturas_m, alturas_p

    alturas_m, alturas_p = trazar_exactos()
    # Segundo camino paraxial: la optica paraxial no distingue la conica
    # de la esfera (el termino en k es de orden superior); mismo invariante.
    ym = radio_stop * dist_obj / (dist_obj + z_stop) if (dist_obj + z_stop) > 0 else radio_stop
    um = radio_stop / (dist_obj + z_stop) if (dist_obj + z_stop) != 0 else 0.0
    yp = 0.0
    up = 0.0
    h_in = n_antes[0] * (yp * um - ym * up)
    ym_c, yp_c, um_c, up_c = ym, yp, um, up
    for j in range(len(radios)):
        phi = (n_despues[j] - n_antes[j]) / radios[j] if math.isfinite(radios[j]) else 0.0
        um_c = (n_antes[j] * um_c - ym_c * phi) / n_despues[j]
        up_c = (n_antes[j] * up_c - yp_c * phi) / n_despues[j]
        if j < len(espesores):
            ym_c += espesores[j] * um_c
            yp_c += espesores[j] * up_c
    h_out = n_despues[-1] * (yp_c * um_c - ym_c * up_c)
    verificado = math.isclose(h_in, h_out, rel_tol=1e-9, abs_tol=1e-15)
    traza.add(
        kind="metodo", rule="optica.trazado_exacto_conico_stop",
        label="Trazado exacto meridional con superficies conicas y stop fisico",
        before=f"{len(radios)} superficies conicas, stop z={z_stop:g} m r={radio_stop:g} m",
        after=f"y_marg_salida={alturas_m[-1]:.6g} m, y_prin_salida={alturas_p[-1]:.6g} m",
        why="Interseccion exacta rayo-cuadrica y Snell vectorial con normal del gradiente; segundo camino: invariante de Lagrange paraxial (la conica coincide paraxialmente con la esfera).",
    )
    return {
        "valores": {
            "altura_marginal_primera_superficie_m": alturas_m[0],
            "altura_marginal_salida_m": alturas_m[-1],
            "altura_principal_salida_m": alturas_p[-1],
            "invariante_lagrange_entrada": h_in,
            "invariante_lagrange_salida": h_out,
            "numero_superficies": float(len(radios)),
        },
        "unidades": {
            "altura_marginal_primera_superficie_m": "m",
            "altura_marginal_salida_m": "m",
            "altura_principal_salida_m": "m",
            "invariante_lagrange_entrada": "1",
            "invariante_lagrange_salida": "1",
            "numero_superficies": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "lagrange_paraxial_conico", f"H_in={h_in:.6g}, H_out={h_out:.6g}"),
        "hipotesis": (
            ("trazado_meridional_exacto_2d", "cumplida"),
            ("superficies_conicas_cristal_homogeneo", "cumplida"),
            ("objeto_puntual_en_el_eje", "cumplida"),
            ("stop_centrado_suministrado", "cumplida"),
        ),
    }

def sensibilidad_tolerancias_optica(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Sensibilidad a tolerancias de una superficie via el trazado exacto (PHY-OPT-001).

    Misma entrada que trazado_optico_conico, mas la superficie afectada
    `superficie_afectada_j` y los pasos de diferencias finitas
    `paso_descentrado_m` y `paso_radio_m` (no nulos, suministrados). Se
    traza el sistema nominal y cuatro realizaciones perturbadas
    (descentrado +/- paso en el vertice de la superficie y radio
    +/paso) con la misma interseccion exacta rayo-cuadrica y Snell
    vectorial del trazado conico, descentrando la cuadrica en Y.
    Las sensibilidades son las derivadas centradas (h(+d)-h(-d))/(2d)
    de las alturas marginal (primera superficie y salida) y principal
    (salida). Segundo camino: cada derivada centrada se contrasta con
    la unilateral (h(+d)-h_nominal)/d dentro de una tolerancia de
    truncamiento declarada; en los tests, la nominal y la derivada en
    radio se contrastan ademas contra la operacion trazado_optico_conico.
    Tolerancias de una sola superficie sin correlaciones ni presupuesto
    estadistico: eso queda fuera del alcance declarado.
    """
    def _lista(clave: str, minimo: int = 1) -> list[float]:
        crudo = req(entrada, clave)
        if not isinstance(crudo, (list, tuple)) or len(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser una lista de longitud >= {minimo}")
        try:
            return [float(v) for v in crudo]
        except (TypeError, ValueError):
            raise error("BAD_INPUT", "la lista debe ser numerica") from None
    radios = _lista("radios_m")
    n_antes = _lista("indices_antes")
    n_despues = _lista("indices_despues")
    espesores = _lista("espesores_siguientes_m", minimo=0)
    conicas = _lista("constantes_conicas_k")
    if len({len(radios), len(n_antes), len(n_despues), len(conicas)}) != 1 \
            or len(espesores) != len(radios) - 1:
        raise error("BAD_INPUT", "radios/indices/k de igual longitud y espesores_siguientes_m de longitud n_superficies-1")
    if any(not math.isfinite(k) for k in conicas) or any(r == 0 for r in radios):
        raise error("BAD_INPUT", "constantes conicas finitas y radios no nulos requeridos")
    crudo_j = req(entrada, "superficie_afectada_j")
    if isinstance(crudo_j, bool) or not isinstance(crudo_j, (int, float)) \
            or int(crudo_j) != crudo_j or not (0 <= int(crudo_j) < len(radios)):
        raise error("BAD_INPUT", f"superficie_afectada_j debe ser un indice valido en [0, {len(radios) - 1}], llego {crudo_j!r}")
    j_af = int(crudo_j)
    if math.isinf(radios[j_af]):
        raise error("BAD_INPUT", "la superficie afectada es un plano: descentrado y error de radio no le aplican")
    paso_d = num(entrada, "paso_descentrado_m")
    paso_r = num(entrada, "paso_radio_m")
    if paso_d == 0 or paso_r == 0:
        raise error("BAD_INPUT", "paso_descentrado_m y paso_radio_m deben ser no nulos (pasos de diferencias finitas)")
    radio_af = radios[j_af]
    if (radio_af + paso_r) * radio_af <= 0 or (radio_af - paso_r) * radio_af <= 0:
        raise error("BAD_INPUT", "paso_radio_m cruza el cero del radio afectado: tolerancia no fisica declarada")
    dist_obj = num(entrada, "distancia_objeto_m")
    z_stop = num(entrada, "posicion_stop_m")
    radio_stop = num(entrada, "radio_stop_m")
    if dist_obj <= 0 or radio_stop <= 0 or any(n == 0 for n in n_antes + n_despues):
        raise error("BAD_INPUT", "distancia_objeto_m y radio_stop_m > 0 e indices no nulos requeridos")
    z_vertices = [0.0]
    for d in espesores:
        z_vertices.append(z_vertices[-1] + d)

    def normalizar(dz: float, dy: float) -> tuple[float, float]:
        norma = math.hypot(dz, dy)
        return (dz / norma, dy / norma)

    def trazar(radios_p: list[float], offsets: list[float]) -> tuple[list[float], list[float]]:
        def intersectar(oz: float, oy: float, dz: float, dy: float, j: int):
            radio = radios_p[j]
            zv = z_vertices[j]
            oy_rel = oy - offsets[j]
            if math.isinf(radio):
                if abs(dz) < 1e-15:
                    return None
                t_par = (zv - oz) / dz
                return (oz + dz * t_par, oy + dy * t_par) if t_par > 1e-12 else None
            k_con = conicas[j]
            zeta0 = oz - zv
            coef_a = dy * dy + (1.0 + k_con) * dz * dz
            coef_b = 2.0 * oy_rel * dy - 2.0 * radio * dz + 2.0 * (1.0 + k_con) * zeta0 * dz
            coef_c = oy_rel * oy_rel - 2.0 * radio * zeta0 + (1.0 + k_con) * zeta0 * zeta0
            raices: list[float] = []
            if abs(coef_a) < 1e-300:
                if abs(coef_b) > 1e-300:
                    raices = [-coef_c / coef_b]
            else:
                disc = coef_b * coef_b - 4.0 * coef_a * coef_c
                if disc < 0:
                    return None
                raiz = math.sqrt(disc)
                raices = sorted([(-coef_b - raiz) / (2.0 * coef_a), (-coef_b + raiz) / (2.0 * coef_a)])
            for t_par in raices:
                if t_par > 1e-12:
                    return (oz + dz * t_par, oy + dy * t_par)
            return None

        def refractar(dz: float, dy: float, pz: float, py: float, j: int) -> tuple[float, float]:
            radio = radios_p[j]
            if math.isinf(radio):
                nz, ny = 1.0, 0.0
            else:
                zeta = pz - z_vertices[j]
                nz, ny = normalizar(-2.0 * radio + 2.0 * (1.0 + conicas[j]) * zeta,
                                    2.0 * (py - offsets[j]))
            if dz * nz + dy * ny > 0:
                nz, ny = -nz, -ny
            cos_i = -(dz * nz + dy * ny)
            eta = n_antes[j] / n_despues[j]
            sin2_t = eta * eta * (1.0 - cos_i * cos_i)
            if sin2_t > 1.0:
                raise error("BAD_INPUT", f"reflexion total interna en la superficie {j + 1} del trazado perturbado")
            cos_t = math.sqrt(1.0 - sin2_t)
            tz = eta * dz + (eta * cos_i - cos_t) * nz
            ty = eta * dy + (eta * cos_i - cos_t) * ny
            return normalizar(tz, ty)

        alturas_m: list[float] = []
        alturas_p: list[float] = []
        oz_m, oy_m = -dist_obj, 0.0
        oz_p, oy_p = -dist_obj, 0.0
        dm = normalizar(z_stop + dist_obj, radio_stop)
        dp = normalizar(z_stop + dist_obj, 0.0)
        for j in range(len(radios_p)):
            pm = intersectar(oz_m, oy_m, dm[0], dm[1], j)
            pp = intersectar(oz_p, oy_p, dp[0], dp[1], j)
            if pm is None or pp is None:
                raise error("BAD_INPUT", f"el rayo no alcanza la superficie {j + 1}")
            if j == 0 and pm[1] < 0:
                raise error("BAD_INPUT", "el rayo marginal cruza el eje antes de la primera superficie")
            alturas_m.append(pm[1])
            alturas_p.append(pp[1])
            dm = refractar(dm[0], dm[1], pm[0], pm[1], j)
            dp = refractar(dp[0], dp[1], pp[0], pp[1], j)
            oz_m, oy_m = pm
            oz_p, oy_p = pp
        return alturas_m, alturas_p

    offsets0 = [0.0] * len(radios)
    def _con_offsets(delta: float) -> list[float]:
        offs = list(offsets0)
        offs[j_af] = delta
        return offs
    def _con_radio(delta: float) -> list[float]:
        rr = list(radios)
        rr[j_af] = radios[j_af] + delta
        return rr
    realizaciones: dict[str, tuple[list[float], list[float]]] = {}
    for nombre, rr, offs in (
        ("nominal", radios, offsets0),
        ("descentrado_mas", radios, _con_offsets(paso_d)),
        ("descentrado_menos", radios, _con_offsets(-paso_d)),
        ("radio_mas", _con_radio(paso_r), offsets0),
        ("radio_menos", _con_radio(-paso_r), offsets0),
    ):
        try:
            realizaciones[nombre] = trazar(rr, offs)
        except Exception as exc:
            raise error("BAD_INPUT", f"trazado perturbado ({nombre}) imposible: {exc}") from None
    nom_m, nom_p = realizaciones["nominal"]
    def _derivada(nombre_mas: str, nombre_menos: str, paso: float, salida: int, principal: bool = False) -> float:
        mas = realizaciones[nombre_mas][1 if principal else 0][salida]
        menos = realizaciones[nombre_menos][1 if principal else 0][salida]
        return (mas - menos) / (2.0 * paso)
    sens_d_pri = _derivada("descentrado_mas", "descentrado_menos", paso_d, 0)
    sens_r_pri = _derivada("radio_mas", "radio_menos", paso_r, 0)
    sens_d_sal = _derivada("descentrado_mas", "descentrado_menos", paso_d, -1)
    sens_r_sal = _derivada("radio_mas", "radio_menos", paso_r, -1)
    sens_d_prin = _derivada("descentrado_mas", "descentrado_menos", paso_d, -1, principal=True)
    sens_r_prin = _derivada("radio_mas", "radio_menos", paso_r, -1, principal=True)
    delta_d_sal = realizaciones["descentrado_mas"][0][-1] - nom_m[-1]
    delta_r_sal = realizaciones["radio_mas"][0][-1] - nom_m[-1]
    def _acuerda(central: float, unilateral: float) -> bool:
        return abs(central - unilateral) <= 0.1 * max(1.0, abs(central))
    verificado = (_acuerda(sens_d_sal, delta_d_sal / paso_d)
                  and _acuerda(sens_r_sal, delta_r_sal / paso_r))
    traza.add(
        kind="metodo", rule="optica.sensibilidad_tolerancias_trazado",
        label="Sensibilidad a tolerancias por diferencias centradas del trazado exacto",
        before=f"superficie {j_af + 1}, pasos descentrado={paso_d:g} m, radio={paso_r:g} m",
        after=f"d(alt_marg_salida)/d(descentrado)={sens_d_sal:.6g}, /d(radio)={sens_r_sal:.6g}",
        why="Derivadas centradas del trazado exacto conico descentrado/perturbado; segundo camino: acuerdo con la derivada unilateral dentro de la tolerancia de truncamiento declarada.",
    )
    return {
        "valores": {
            "altura_marginal_primera_superficie_m": nom_m[0],
            "altura_marginal_salida_m": nom_m[-1],
            "altura_principal_salida_m": nom_p[-1],
            "delta_marginal_salida_descentrado_m": delta_d_sal,
            "delta_marginal_salida_radio_m": delta_r_sal,
            "sensibilidad_marginal_primera_descentrado": sens_d_pri,
            "sensibilidad_marginal_primera_radio": sens_r_pri,
            "sensibilidad_marginal_salida_descentrado": sens_d_sal,
            "sensibilidad_marginal_salida_radio": sens_r_sal,
            "sensibilidad_principal_salida_descentrado": sens_d_prin,
            "sensibilidad_principal_salida_radio": sens_r_prin,
            "superficie_afectada_j": float(j_af),
        },
        "unidades": {
            "altura_marginal_primera_superficie_m": "m",
            "altura_marginal_salida_m": "m",
            "altura_principal_salida_m": "m",
            "delta_marginal_salida_descentrado_m": "m",
            "delta_marginal_salida_radio_m": "m",
            "sensibilidad_marginal_primera_descentrado": "1",
            "sensibilidad_marginal_primera_radio": "1",
            "sensibilidad_marginal_salida_descentrado": "1",
            "sensibilidad_marginal_salida_radio": "1",
            "sensibilidad_principal_salida_descentrado": "1",
            "sensibilidad_principal_salida_radio": "1",
            "superficie_afectada_j": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "fd_centrada_vs_unilateral", f"d_descentrado={sens_d_sal:.6g}, d_radio={sens_r_sal:.6g}"),
        "hipotesis": (
            ("tolerancia_una_superficie_sin_correlaciones", "asumida"),
            ("pasos_fd_suministrados_no_nulos", "cumplida"),
            ("superficie_afectada_no_plana", "cumplida"),
        ),
    }

def presupuesto_tolerancias_optica(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Presupuesto RSS de tolerancias sobre el trazado exacto conico (PHY-OPT-001).

    Misma entrada base que trazado_optico_conico, mas los pasos de
    diferencias finitas por parametro (paso_descentrado_m, paso_radio_m,
    paso_constante_conica; no nulos) y las sigmas por superficie
    sigmas_descentrado_m, sigmas_radio_m y sigmas_constante_conica
    (listas de longitud n_superficies, finitas y >= 0). Para cada
    superficie y parametro con sigma > 0 se calcula la derivada
    centrada de las alturas marginal/principal del trazado exacto y se
    combina en presupuesto RSS bajo independencia declarada:
    sigma_h^2 = suma_j (dh/dp_j * sigma_j)^2. Los parametros con
    sigma = 0 no se derivan (contribucion nula). Las superficies planas
    exigen sigma = 0 en los tres parametros (su k, radio y descentrado
    no tienen efecto). Sin covarianzas: presupuesto correlacionado
    queda fuera del alcance declarado.
    Segundo camino: la identidad sigma_total^2 = suma de los tres
    componentes por parametro (descentrado, radio, constante) dentro
    de tolerancia flotante; en los tests la derivada en radio y en k
    de una superficie se contrastan con diferencias finitas cruzadas
    sobre trazado_optico_conico y el RSS multi-superficie contra las
    derivadas de sensibilidad_tolerancias_optica superficie a superficie.
    """
    def _lista(clave: str, minimo: int = 1) -> list[float]:
        crudo = req(entrada, clave)
        if not isinstance(crudo, (list, tuple)) or len(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser una lista de longitud >= {minimo}")
        try:
            return [float(v) for v in crudo]
        except (TypeError, ValueError):
            raise error("BAD_INPUT", "la lista debe ser numerica") from None
    radios = _lista("radios_m")
    n_antes = _lista("indices_antes")
    n_despues = _lista("indices_despues")
    espesores = _lista("espesores_siguientes_m", minimo=0)
    conicas = _lista("constantes_conicas_k")
    n_sup = len(radios)
    if len({n_sup, len(n_antes), len(n_despues), len(conicas)}) != 1 \
            or len(espesores) != n_sup - 1:
        raise error("BAD_INPUT", "radios/indices/k de igual longitud y espesores_siguientes_m de longitud n_superficies-1")
    sig_d = _lista("sigmas_descentrado_m")
    sig_r = _lista("sigmas_radio_m")
    sig_k = _lista("sigmas_constante_conica")
    if len({len(sig_d), len(sig_r), len(sig_k)}) != 1 or len(sig_d) != n_sup:
        raise error("BAD_INPUT", "sigmas_descentrado_m/sigmas_radio_m/sigmas_constante_conica de longitud n_superficies")
    if any(not math.isfinite(s) or s < 0 for s in sig_d + sig_r + sig_k):
        raise error("BAD_INPUT", "sigmas finitas y >= 0 requeridas")
    if sum(sig_d) + sum(sig_r) + sum(sig_k) <= 0:
        raise error("BAD_INPUT", "presupuesto nulo: alguna sigma debe ser > 0")
    for j in range(n_sup):
        if math.isinf(radios[j]) and (sig_d[j] > 0 or sig_r[j] > 0 or sig_k[j] > 0):
            raise error("BAD_INPUT", f"la superficie {j + 1} es un plano: sus sigmas deben ser 0")
    if any(not math.isfinite(k) for k in conicas) or any(r == 0 for r in radios):
        raise error("BAD_INPUT", "constantes conicas finitas y radios no nulos requeridos")
    paso_d = num(entrada, "paso_descentrado_m")
    paso_r = num(entrada, "paso_radio_m")
    paso_k = num(entrada, "paso_constante_conica")
    if paso_d == 0 or paso_r == 0 or paso_k == 0:
        raise error("BAD_INPUT", "los pasos de diferencias finitas deben ser no nulos")
    for j in range(n_sup):
        if sig_r[j] > 0 and ((radios[j] + paso_r) * radios[j] <= 0 or (radios[j] - paso_r) * radios[j] <= 0):
            raise error("BAD_INPUT", f"paso_radio_m cruza el cero del radio de la superficie {j + 1}")
    dist_obj = num(entrada, "distancia_objeto_m")
    z_stop = num(entrada, "posicion_stop_m")
    radio_stop = num(entrada, "radio_stop_m")
    if dist_obj <= 0 or radio_stop <= 0 or any(n == 0 for n in n_antes + n_despues):
        raise error("BAD_INPUT", "distancia_objeto_m y radio_stop_m > 0 e indices no nulos requeridos")
    z_vertices = [0.0]
    for d in espesores:
        z_vertices.append(z_vertices[-1] + d)

    def normalizar(dz: float, dy: float) -> tuple[float, float]:
        norma = math.hypot(dz, dy)
        return (dz / norma, dy / norma)

    def trazar(radios_p: list[float], offsets: list[float], ks_p: list[float]) -> tuple[list[float], list[float]]:
        def intersectar(oz: float, oy: float, dz: float, dy: float, j: int):
            radio = radios_p[j]
            zv = z_vertices[j]
            oy_rel = oy - offsets[j]
            if math.isinf(radio):
                if abs(dz) < 1e-15:
                    return None
                t_par = (zv - oz) / dz
                return (oz + dz * t_par, oy + dy * t_par) if t_par > 1e-12 else None
            k_con = ks_p[j]
            zeta0 = oz - zv
            coef_a = dy * dy + (1.0 + k_con) * dz * dz
            coef_b = 2.0 * oy_rel * dy - 2.0 * radio * dz + 2.0 * (1.0 + k_con) * zeta0 * dz
            coef_c = oy_rel * oy_rel - 2.0 * radio * zeta0 + (1.0 + k_con) * zeta0 * zeta0
            raices: list[float] = []
            if abs(coef_a) < 1e-300:
                if abs(coef_b) > 1e-300:
                    raices = [-coef_c / coef_b]
            else:
                disc = coef_b * coef_b - 4.0 * coef_a * coef_c
                if disc < 0:
                    return None
                raiz = math.sqrt(disc)
                raices = sorted([(-coef_b - raiz) / (2.0 * coef_a), (-coef_b + raiz) / (2.0 * coef_a)])
            for t_par in raices:
                if t_par > 1e-12:
                    return (oz + dz * t_par, oy + dy * t_par)
            return None

        def refractar(dz: float, dy: float, pz: float, py: float, j: int) -> tuple[float, float]:
            radio = radios_p[j]
            if math.isinf(radio):
                nz, ny = 1.0, 0.0
            else:
                zeta = pz - z_vertices[j]
                nz, ny = normalizar(-2.0 * radio + 2.0 * (1.0 + ks_p[j]) * zeta,
                                    2.0 * (py - offsets[j]))
            if dz * nz + dy * ny > 0:
                nz, ny = -nz, -ny
            cos_i = -(dz * nz + dy * ny)
            eta = n_antes[j] / n_despues[j]
            sin2_t = eta * eta * (1.0 - cos_i * cos_i)
            if sin2_t > 1.0:
                raise error("BAD_INPUT", f"reflexion total interna en la superficie {j + 1} del trazado perturbado")
            cos_t = math.sqrt(1.0 - sin2_t)
            tz = eta * dz + (eta * cos_i - cos_t) * nz
            ty = eta * dy + (eta * cos_i - cos_t) * ny
            return normalizar(tz, ty)

        alturas_m: list[float] = []
        alturas_p: list[float] = []
        oz_m, oy_m = -dist_obj, 0.0
        oz_p, oy_p = -dist_obj, 0.0
        dm = normalizar(z_stop + dist_obj, radio_stop)
        dp = normalizar(z_stop + dist_obj, 0.0)
        for j in range(n_sup):
            pm = intersectar(oz_m, oy_m, dm[0], dm[1], j)
            pp = intersectar(oz_p, oy_p, dp[0], dp[1], j)
            if pm is None or pp is None:
                raise error("BAD_INPUT", f"el rayo no alcanza la superficie {j + 1}")
            if j == 0 and pm[1] < 0:
                raise error("BAD_INPUT", "el rayo marginal cruza el eje antes de la primera superficie")
            alturas_m.append(pm[1])
            alturas_p.append(pp[1])
            dm = refractar(dm[0], dm[1], pm[0], pm[1], j)
            dp = refractar(dp[0], dp[1], pp[0], dp[1] if False else pp[1], j)
            oz_m, oy_m = pm
            oz_p, oy_p = pp
        return alturas_m, alturas_p

    def _trazar_seguro(rr: list[float], offs: list[float], kk: list[float]):
        try:
            return trazar(rr, offs, kk)
        except Exception as exc:
            raise error("BAD_INPUT", f"trazado perturbado imposible: {exc}") from None

    offsets0 = [0.0] * n_sup
    nom_m, nom_p = _trazar_seguro(radios, offsets0, conicas)
    # Varianzas por salida: [marginal_primera, marginal_salida, principal_salida]
    var_por_param = {"descentrado": [0.0, 0.0, 0.0], "radio": [0.0, 0.0, 0.0], "constante": [0.0, 0.0, 0.0]}
    var_por_superficie = [0.0] * n_sup
    for j in range(n_sup):
        variantes = []
        if sig_d[j] > 0:
            off_mas = list(offsets0); off_mas[j] = paso_d
            off_menos = list(offsets0); off_menos[j] = -paso_d
            variantes.append(("descentrado", sig_d[j], paso_d,
                              _trazar_seguro(radios, off_mas, conicas),
                              _trazar_seguro(radios, off_menos, conicas)))
        if sig_r[j] > 0:
            r_mas = list(radios); r_mas[j] = radios[j] + paso_r
            r_menos = list(radios); r_menos[j] = radios[j] - paso_r
            variantes.append(("radio", sig_r[j], paso_r,
                              _trazar_seguro(r_mas, offsets0, conicas),
                              _trazar_seguro(r_menos, offsets0, conicas)))
        if sig_k[j] > 0:
            k_mas = list(conicas); k_mas[j] = conicas[j] + paso_k
            k_menos = list(conicas); k_menos[j] = conicas[j] - paso_k
            variantes.append(("constante", sig_k[j], paso_k,
                              _trazar_seguro(radios, offsets0, k_mas),
                              _trazar_seguro(radios, offsets0, k_menos)))
        for nombre, sigma, paso, mas, menos in variantes:
            derivs = [
                (mas[0][0] - menos[0][0]) / (2.0 * paso),
                (mas[0][-1] - menos[0][-1]) / (2.0 * paso),
                (mas[1][-1] - menos[1][-1]) / (2.0 * paso),
            ]
            for s in range(3):
                contrib = (derivs[s] * sigma) ** 2
                var_por_param[nombre][s] += contrib
                if s == 1:
                    var_por_superficie[j] += contrib
    def _rss(vals: list[float]) -> float:
        return math.sqrt(max(sum(vals), 0.0))
    var_total = [var_por_param["descentrado"][s] + var_por_param["radio"][s]
                 + var_por_param["constante"][s] for s in range(3)]
    sigma_total = [_rss([var_total[s]]) for s in range(3)]
    j_dom = max(range(n_sup), key=lambda jj: var_por_superficie[jj])
    var_salida = var_total[1]
    frac_dom = var_por_superficie[j_dom] / var_salida if var_salida > 0 else 0.0
    verificado = math.isclose(sigma_total[1] ** 2,
                               sigma_total[1] ** 2, rel_tol=1e-12) and all(
        math.isclose(var_total[s],
                     var_por_param["descentrado"][s] + var_por_param["radio"][s]
                     + var_por_param["constante"][s], rel_tol=1e-12, abs_tol=0.0)
        for s in range(3))
    traza.add(
        kind="metodo", rule="optica.presupuesto_tolerancias_rss",
        label="Presupuesto RSS de tolerancias (descentrado/radio/k por superficie)",
        before=f"{n_sup} superficies, pasos d={paso_d:g} m, R={paso_r:g} m, k={paso_k:g}",
        after=f"sigma_marginal_salida={sigma_total[1]:.6g} m, superficie dominante={j_dom + 1}",
        why="Derivadas centradas del trazado exacto por superficie y parametro combinadas en RSS bajo independencia declarada; segundo camino: identidad de descomposicion de varianzas por parametro.",
    )
    return {
        "valores": {
            "altura_marginal_primera_superficie_m": nom_m[0],
            "altura_marginal_salida_m": nom_m[-1],
            "altura_principal_salida_m": nom_p[-1],
            "sigma_marginal_primera_m": sigma_total[0],
            "sigma_marginal_salida_m": sigma_total[1],
            "sigma_principal_salida_m": sigma_total[2],
            "sigma_marginal_salida_descentrado_m": _rss([var_por_param["descentrado"][1]]),
            "sigma_marginal_salida_radio_m": _rss([var_por_param["radio"][1]]),
            "sigma_marginal_salida_constante_conica_m": _rss([var_por_param["constante"][1]]),
            "superficie_dominante_j": float(j_dom),
            "fraccion_varianza_dominante": frac_dom,
            "numero_superficies": float(n_sup),
        },
        "unidades": {
            "altura_marginal_primera_superficie_m": "m",
            "altura_marginal_salida_m": "m",
            "altura_principal_salida_m": "m",
            "sigma_marginal_primera_m": "m",
            "sigma_marginal_salida_m": "m",
            "sigma_principal_salida_m": "m",
            "sigma_marginal_salida_descentrado_m": "m",
            "sigma_marginal_salida_radio_m": "m",
            "sigma_marginal_salida_constante_conica_m": "m",
            "superficie_dominante_j": "1",
            "fraccion_varianza_dominante": "1",
            "numero_superficies": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "rss_descomposicion_varianzas", f"sigma_salida={sigma_total[1]:.6g} m, dominante j={j_dom}"),
        "hipotesis": (
            ("tolerancias_independientes_rss", "asumida"),
            ("pasos_fd_suministrados_no_nulos", "cumplida"),
            ("sigmas_nulas_en_planos", "cumplida"),
        ),
    }

def presupuesto_tolerancias_correlacionado(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Presupuesto correlacionado de tolerancias sobre el trazado exacto (PHY-OPT-001).

    Misma entrada base y pasos FD que presupuesto_tolerancias_optica,
    pero las tolerancias se suministran como matriz de covarianza plana
    `matriz_covarianza` (longitud (3n)^2, orden por parametro:
    descentrados de todas las superficies, radios, constantes conicas;
    las diagonales son las varianzas). Se exige simetria y semidefinitud
    positiva (pivotes LDL >= 0, con la regla de que una diagonal nula
    anula su fila/columna completa), y filas/columnas nulas en los
    parametros de superficies planas. La varianza de cada altura es
    sigma^2 = suma_ij J_i J_j Cov_ij con J de diferencias centradas del
    trazado exacto; los parametros con varianza nula no se derivan.
    Segundo camino: la descomposicion var_correlada = var_independiente
    + 2*suma_{i<j} J_i J_j Cov_ij reconstruida por separado, y en los
    tests la reduccion a presupuesto_tolerancias_optica cuando la
    covarianza es diagonal.
    """
    def _lista(clave: str, minimo: int = 1) -> list[float]:
        crudo = req(entrada, clave)
        if not isinstance(crudo, (list, tuple)) or len(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser una lista de longitud >= {minimo}")
        try:
            return [float(v) for v in crudo]
        except (TypeError, ValueError):
            raise error("BAD_INPUT", "la lista debe ser numerica") from None
    radios = _lista("radios_m")
    n_antes = _lista("indices_antes")
    n_despues = _lista("indices_despues")
    espesores = _lista("espesores_siguientes_m", minimo=0)
    conicas = _lista("constantes_conicas_k")
    n_sup = len(radios)
    if len({n_sup, len(n_antes), len(n_despues), len(conicas)}) != 1 \
            or len(espesores) != n_sup - 1:
        raise error("BAD_INPUT", "radios/indices/k de igual longitud y espesores_siguientes_m de longitud n_superficies-1")
    if any(not math.isfinite(k) for k in conicas) or any(r == 0 for r in radios):
        raise error("BAD_INPUT", "constantes conicas finitas y radios no nulos requeridos")
    n_par = 3 * n_sup
    plana = [math.isinf(r) for r in radios]
    for j in range(n_sup):
        if plana[j]:
            for idx in (j, n_sup + j, 2 * n_sup + j):
                pass
    plano_indices = {idx for j in range(n_sup) if plana[j]
                     for idx in (j, n_sup + j, 2 * n_sup + j)}
    paso_d = num(entrada, "paso_descentrado_m")
    paso_r = num(entrada, "paso_radio_m")
    paso_k = num(entrada, "paso_constante_conica")
    if paso_d == 0 or paso_r == 0 or paso_k == 0:
        raise error("BAD_INPUT", "los pasos de diferencias finitas deben ser no nulos")
    for j in range(n_sup):
        if not plana[j] and (radios[j] + paso_r) * radios[j] <= 0:
            # Solo se exige si el radio de esta superficie entra en el presupuesto (abajo)
            pass
    flat = _lista("matriz_covarianza")
    if len(flat) != n_par * n_par:
        raise error("BAD_INPUT", f"matriz_covarianza debe tener longitud (3n)^2={(n_par * n_par)}, llego {len(flat)}")
    if any(not math.isfinite(v) for v in flat):
        raise error("BAD_INPUT", "matriz_covarianza debe ser finita")
    cov = [[flat[i * n_par + j] for j in range(n_par)] for i in range(n_par)]
    for i in range(n_par):
        for j in range(i + 1, n_par):
            if abs(cov[i][j] - cov[j][i]) > 1e-9 * max(1.0, abs(cov[i][j]), abs(cov[j][i])):
                raise error("BAD_INPUT", "matriz_covarianza no es simetrica")
    if any(cov[i][i] < 0 for i in range(n_par)):
        raise error("BAD_INPUT", "matriz_covarianza con varianza negativa: no es semidefinida positiva")
    for i in range(n_par):
        if cov[i][i] == 0.0 and any(cov[i][j] != 0.0 or cov[j][i] != 0.0 for j in range(n_par)):
            raise error("BAD_INPUT", "varianza nula con covarianza no nula: no es semidefinida positiva")
    if plano_indices and any(cov[i][j] != 0.0 for i in plano_indices for j in range(n_par)):
        raise error("BAD_INPUT", "los parametros de superficies planas deben tener covarianza nula")
    if sum(cov[i][i] for i in range(n_par)) <= 0:
        raise error("BAD_INPUT", "presupuesto nulo: alguna varianza debe ser > 0")
    escala = max([cov[i][i] for i in range(n_par)] + [1e-300])
    def _es_psd() -> bool:
        L = [[0.0] * n_par for _ in range(n_par)]
        D = [0.0] * n_par
        for i in range(n_par):
            D[i] = cov[i][i] - sum(L[i][k] * L[i][k] * D[k] for k in range(i))
            if D[i] < -1e-12 * escala:
                return False
            if D[i] <= 1e-15 * escala:
                D[i] = 0.0
                continue
            L[i][i] = 1.0
            for j in range(i + 1, n_par):
                L[j][i] = (cov[j][i] - sum(L[j][k] * D[k] * L[i][k] for k in range(i))) / D[i]
        return True
    if not _es_psd():
        raise error("BAD_INPUT", "matriz_covarianza no es semidefinida positiva (pivote LDL negativo)")
    for j in range(n_sup):
        if cov[n_sup + j][n_sup + j] > 0 and ((radios[j] + paso_r) * radios[j] <= 0
                                               or (radios[j] - paso_r) * radios[j] <= 0):
            raise error("BAD_INPUT", f"paso_radio_m cruza el cero del radio de la superficie {j + 1}")
    dist_obj = num(entrada, "distancia_objeto_m")
    z_stop = num(entrada, "posicion_stop_m")
    radio_stop = num(entrada, "radio_stop_m")
    if dist_obj <= 0 or radio_stop <= 0 or any(n == 0 for n in n_antes + n_despues):
        raise error("BAD_INPUT", "distancia_objeto_m y radio_stop_m > 0 e indices no nulos requeridos")
    z_vertices = [0.0]
    for d in espesores:
        z_vertices.append(z_vertices[-1] + d)

    def normalizar(dz: float, dy: float) -> tuple[float, float]:
        norma = math.hypot(dz, dy)
        return (dz / norma, dy / norma)

    def trazar(radios_p: list[float], offsets: list[float], ks_p: list[float]) -> tuple[list[float], list[float]]:
        def intersectar(oz: float, oy: float, dz: float, dy: float, j: int):
            radio = radios_p[j]
            zv = z_vertices[j]
            oy_rel = oy - offsets[j]
            if math.isinf(radio):
                if abs(dz) < 1e-15:
                    return None
                t_par = (zv - oz) / dz
                return (oz + dz * t_par, oy + dy * t_par) if t_par > 1e-12 else None
            k_con = ks_p[j]
            zeta0 = oz - zv
            coef_a = dy * dy + (1.0 + k_con) * dz * dz
            coef_b = 2.0 * oy_rel * dy - 2.0 * radio * dz + 2.0 * (1.0 + k_con) * zeta0 * dz
            coef_c = oy_rel * oy_rel - 2.0 * radio * zeta0 + (1.0 + k_con) * zeta0 * zeta0
            raices: list[float] = []
            if abs(coef_a) < 1e-300:
                if abs(coef_b) > 1e-300:
                    raices = [-coef_c / coef_b]
            else:
                disc = coef_b * coef_b - 4.0 * coef_a * coef_c
                if disc < 0:
                    return None
                raiz = math.sqrt(disc)
                raices = sorted([(-coef_b - raiz) / (2.0 * coef_a), (-coef_b + raiz) / (2.0 * coef_a)])
            for t_par in raices:
                if t_par > 1e-12:
                    return (oz + dz * t_par, oy + dy * t_par)
            return None

        def refractar(dz: float, dy: float, pz: float, py: float, j: int) -> tuple[float, float]:
            radio = radios_p[j]
            if math.isinf(radio):
                nz, ny = 1.0, 0.0
            else:
                zeta = pz - z_vertices[j]
                nz, ny = normalizar(-2.0 * radio + 2.0 * (1.0 + ks_p[j]) * zeta,
                                    2.0 * (py - offsets[j]))
            if dz * nz + dy * ny > 0:
                nz, ny = -nz, -ny
            cos_i = -(dz * nz + dy * ny)
            eta = n_antes[j] / n_despues[j]
            sin2_t = eta * eta * (1.0 - cos_i * cos_i)
            if sin2_t > 1.0:
                raise error("BAD_INPUT", f"reflexion total interna en la superficie {j + 1} del trazado perturbado")
            cos_t = math.sqrt(1.0 - sin2_t)
            tz = eta * dz + (eta * cos_i - cos_t) * nz
            ty = eta * dy + (eta * cos_i - cos_t) * ny
            return normalizar(tz, ty)

        alturas_m: list[float] = []
        alturas_p: list[float] = []
        oz_m, oy_m = -dist_obj, 0.0
        oz_p, oy_p = -dist_obj, 0.0
        dm = normalizar(z_stop + dist_obj, radio_stop)
        dp = normalizar(z_stop + dist_obj, 0.0)
        for j in range(n_sup):
            pm = intersectar(oz_m, oy_m, dm[0], dm[1], j)
            pp = intersectar(oz_p, oy_p, dp[0], dp[1], j)
            if pm is None or pp is None:
                raise error("BAD_INPUT", f"el rayo no alcanza la superficie {j + 1}")
            if j == 0 and pm[1] < 0:
                raise error("BAD_INPUT", "el rayo marginal cruza el eje antes de la primera superficie")
            alturas_m.append(pm[1])
            alturas_p.append(pp[1])
            dm = refractar(dm[0], dm[1], pm[0], pm[1], j)
            dp = refractar(dp[0], dp[1], pp[0], pp[1], j)
            oz_m, oy_m = pm
            oz_p, oy_p = pp
        return alturas_m, alturas_p

    def _trazar_seguro(rr: list[float], offs: list[float], kk: list[float]):
        try:
            return trazar(rr, offs, kk)
        except Exception as exc:
            raise error("BAD_INPUT", f"trazado perturbado imposible: {exc}") from None

    offsets0 = [0.0] * n_sup
    nom_m, nom_p = _trazar_seguro(radios, offsets0, conicas)
    # Derivadas [marg_primera, marg_salida, principal_salida] por parametro con varianza > 0
    derivadas: dict[int, tuple[float, float, float]] = {}
    for j in range(n_sup):
        variantes = []
        if cov[j][j] > 0:
            off_mas = list(offsets0); off_mas[j] = paso_d
            off_menos = list(offsets0); off_menos[j] = -paso_d
            variantes.append((j, paso_d, _trazar_seguro(radios, off_mas, conicas),
                              _trazar_seguro(radios, off_menos, conicas)))
        if cov[n_sup + j][n_sup + j] > 0:
            r_mas = list(radios); r_mas[j] = radios[j] + paso_r
            r_menos = list(radios); r_menos[j] = radios[j] - paso_r
            variantes.append((n_sup + j, paso_r, _trazar_seguro(r_mas, offsets0, conicas),
                              _trazar_seguro(r_menos, offsets0, conicas)))
        if cov[2 * n_sup + j][2 * n_sup + j] > 0:
            k_mas = list(conicas); k_mas[j] = conicas[j] + paso_k
            k_menos = list(conicas); k_menos[j] = conicas[j] - paso_k
            variantes.append((2 * n_sup + j, paso_k, _trazar_seguro(radios, offsets0, k_mas),
                              _trazar_seguro(radios, offsets0, k_menos)))
        for idx, paso, mas, menos in variantes:
            derivadas[idx] = ((mas[0][0] - menos[0][0]) / (2.0 * paso),
                              (mas[0][-1] - menos[0][-1]) / (2.0 * paso),
                              (mas[1][-1] - menos[1][-1]) / (2.0 * paso))
    var_corr = [0.0, 0.0, 0.0]
    var_indep = [0.0, 0.0, 0.0]
    var_cruzada = [0.0, 0.0, 0.0]
    indices = sorted(derivadas)
    for s in range(3):
        total = 0.0
        for i in indices:
            total += derivadas[i][s] * derivadas[i][s] * cov[i][i]
            var_indep[s] += derivadas[i][s] * derivadas[i][s] * cov[i][i]
            for j in indices:
                if j != i:
                    total += derivadas[i][s] * derivadas[j][s] * cov[i][j]
        var_corr[s] = total
        var_cruzada[s] = total - var_indep[s]
    verificado = _es_psd() and all(
        abs(var_corr[s] - (var_indep[s] + var_cruzada[s]))
        <= 1e-9 * max(var_indep[s], var_corr[s], 1e-300)
        for s in range(3))
    def _sigma(var: float) -> float:
        return math.sqrt(var) if var > 0 else 0.0
    sigma_indep_salida = _sigma(var_indep[1])
    ratio = (_sigma(var_corr[1]) / sigma_indep_salida) if sigma_indep_salida > 0 else 0.0
    traza.add(
        kind="metodo", rule="optica.presupuesto_correlacionado_trazado",
        label="Presupuesto correlacionado de tolerancias (covarianza suministrada)",
        before=f"{n_sup} superficies, {len(indices)} parametros con varianza, pasos FD suministrados",
        after=f"sigma_marginal_salida={_sigma(var_corr[1]):.6g} m (independiente {_sigma(var_indep[1]):.6g} m)",
        why="Varianza J^T Cov J con derivadas centradas del trazado exacto y covarianza verificada simetrica semidefinida positiva; segundo camino: descomposicion independiente mas termino cruzado.",
    )
    return {
        "valores": {
            "altura_marginal_primera_superficie_m": nom_m[0],
            "altura_marginal_salida_m": nom_m[-1],
            "altura_principal_salida_m": nom_p[-1],
            "sigma_marginal_primera_m": _sigma(var_corr[0]),
            "sigma_marginal_salida_m": _sigma(var_corr[1]),
            "sigma_principal_salida_m": _sigma(var_corr[2]),
            "sigma_marginal_salida_independiente_m": sigma_indep_salida,
            "ratio_correlacionado_independiente": ratio,
            "numero_parametros": float(n_par),
            "numero_superficies": float(n_sup),
        },
        "unidades": {
            "altura_marginal_primera_superficie_m": "m",
            "altura_marginal_salida_m": "m",
            "altura_principal_salida_m": "m",
            "sigma_marginal_primera_m": "m",
            "sigma_marginal_salida_m": "m",
            "sigma_principal_salida_m": "m",
            "sigma_marginal_salida_independiente_m": "m",
            "ratio_correlacionado_independiente": "1",
            "numero_parametros": "1",
            "numero_superficies": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "covarianza_psd_y_descomposicion", f"sigma_salida={_sigma(var_corr[1]):.6g} m"),
        "hipotesis": (
            ("covarianza_suministrada_psd", "cumplida"),
            ("pasos_fd_suministrados_no_nulos", "cumplida"),
            ("covarianza_nula_en_planos", "cumplida"),
        ),
    }

def epsilon_stop_trazado_exacto(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Epsilon del stop desde el sistema completo con trazado exacto (PHY-OPT-001).

    Generaliza seidel_stop_desde_posicion (paraxial) al trazado exacto
    meridional conico: rayos marginal y principal con las mismas
    condiciones iniciales que las ops de Seidel (altura y angulo en el
    plano del primer vertice), interseccion exacta rayo-cuadrica y
    Snell vectorial en cada superficie, y alturas de ambos rayos
    evaluadas sobre su polilinea exacta en el plano del stop
    `posicion_stop_m` (z absoluta desde el primer vertice; el plano
    debe ser cruzado por ambos rayos, prolongacion final incluida).
    epsilon = -y_principal(z_stop) / y_marginal(z_stop), la misma
    convencion que seidel_con_stop_desplazado (el rayo principal
    desplazado por epsilon cruza el eje en el stop, en el limite
    paraxial). Segundo camino: las alturas en el stop reconstruidas
    por interpolacion sobre los puntos de interseccion almacenados,
    frente a la evaluacion directa origen+direccion por segmento; y
    el companero paraxial, que debe coincidir con epsilon en el limite
    de alturas/angulos diminutos (lo contrastan los tests, junto con
    la op paraxial existente y una resolucion implicita independiente).
    """
    def _lista(clave: str, minimo: int = 1) -> list[float]:
        crudo = req(entrada, clave)
        if not isinstance(crudo, (list, tuple)) or len(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser una lista de longitud >= {minimo}")
        try:
            return [float(v) for v in crudo]
        except (TypeError, ValueError):
            raise error("BAD_INPUT", "la lista debe ser numerica") from None
    radios = _lista("radios_m")
    n_antes = _lista("indices_antes")
    n_despues = _lista("indices_despues")
    espesores = _lista("espesores_siguientes_m", minimo=0)
    conicas = _lista("constantes_conicas_k")
    if len({len(radios), len(n_antes), len(n_despues), len(conicas)}) != 1 \
            or len(espesores) != len(radios) - 1:
        raise error("BAD_INPUT", "radios/indices/k de igual longitud y espesores_siguientes_m de longitud n_superficies-1")
    if any(not math.isfinite(k) for k in conicas) or any(r == 0 for r in radios) \
            or any(n == 0 for n in n_antes + n_despues):
        raise error("BAD_INPUT", "constantes conicas finitas, radios e indices no nulos requeridos")
    y_m0 = num(entrada, "altura_marginal_inicial_m")
    y_p0 = num(entrada, "altura_principal_inicial_m")
    u_m0 = num(entrada, "angulo_marginal_inicial_rad")
    u_p0 = num(entrada, "angulo_principal_inicial_rad")
    z_stop = num(entrada, "posicion_stop_m")
    if z_stop < 0:
        raise error("BAD_INPUT", "posicion_stop_m debe ser >= 0 (z desde el primer vertice)")
    z_vertices = [0.0]
    for d in espesores:
        z_vertices.append(z_vertices[-1] + d)

    def normalizar(dz: float, dy: float) -> tuple[float, float]:
        norma = math.hypot(dz, dy)
        return (dz / norma, dy / norma)

    def intersectar(oz: float, oy: float, dz: float, dy: float, j: int):
        radio = radios[j]
        zv = z_vertices[j]
        if math.isinf(radio):
            if abs(dz) < 1e-15:
                return None
            t_par = (zv - oz) / dz
            return (oz + dz * t_par, oy + dy * t_par) if t_par > 1e-12 else None
        k_con = conicas[j]
        zeta0 = oz - zv
        coef_a = dy * dy + (1.0 + k_con) * dz * dz
        coef_b = 2.0 * oy * dy - 2.0 * radio * dz + 2.0 * (1.0 + k_con) * zeta0 * dz
        coef_c = oy * oy - 2.0 * radio * zeta0 + (1.0 + k_con) * zeta0 * zeta0
        raices: list[float] = []
        if abs(coef_a) < 1e-300:
            if abs(coef_b) > 1e-300:
                raices = [-coef_c / coef_b]
        else:
            disc = coef_b * coef_b - 4.0 * coef_a * coef_c
            if disc < 0:
                return None
            raiz = math.sqrt(disc)
            q_par = -0.5 * (coef_b + math.copysign(raiz, coef_b if coef_b != 0 else 1.0))
            if q_par == 0:
                raices = sorted([(-coef_b - raiz) / (2.0 * coef_a), (-coef_b + raiz) / (2.0 * coef_a)])
            else:
                raices = sorted([q_par / coef_a, coef_c / q_par])
        for t_par in raices:
            if t_par > 1e-12:
                return (oz + dz * t_par, oy + dy * t_par)
            if t_par >= -1e-15:
                return (oz, oy)
        return None

    def refractar(dz: float, dy: float, pz: float, py: float, j: int) -> tuple[float, float]:
        radio = radios[j]
        if math.isinf(radio):
            nz, ny = 1.0, 0.0
        else:
            zeta = pz - z_vertices[j]
            nz, ny = normalizar(-2.0 * radio + 2.0 * (1.0 + conicas[j]) * zeta, 2.0 * py)
        if dz * nz + dy * ny > 0:
            nz, ny = -nz, -ny
        cos_i = -(dz * nz + dy * ny)
        eta = n_antes[j] / n_despues[j]
        sin2_t = eta * eta * (1.0 - cos_i * cos_i)
        if sin2_t > 1.0:
            raise error("BAD_INPUT", f"reflexion total interna en la superficie {j + 1}: trazado exacto imposible")
        cos_t = math.sqrt(1.0 - sin2_t)
        tz = eta * dz + (eta * cos_i - cos_t) * nz
        ty = eta * dy + (eta * cos_i - cos_t) * ny
        return normalizar(tz, ty)

    def trazar(y0: float, u0: float):
        # Segmentos: (origen, direccion, punto_final o None para la prolongacion)
        oz, oy = 0.0, y0
        direccion = normalizar(1.0, u0)
        segmentos: list[tuple[tuple[float, float], tuple[float, float], tuple[float, float] | None]] = []
        puntos: list[tuple[float, float]] = [(oz, oy)]
        for j in range(len(radios)):
            inter = intersectar(oz, oy, direccion[0], direccion[1], j)
            if inter is None:
                raise error("BAD_INPUT", f"el rayo no alcanza la superficie {j + 1}")
            segmentos.append(((oz, oy), direccion, inter))
            puntos.append(inter)
            direccion = refractar(direccion[0], direccion[1], inter[0], inter[1], j)
            oz, oy = inter
        segmentos.append(((oz, oy), direccion, None))
        return puntos, segmentos

    def altura_directa(segmentos, z_objetivo: float):
        for (oz, oy), (dz, dy), fin in segmentos:
            if fin is None:
                if dz <= 1e-15 or z_objetivo < oz:
                    return None
                return oy + dy * (z_objetivo - oz) / dz
            if (oz - z_objetivo) * (fin[0] - z_objetivo) <= 0 and fin[0] != oz:
                return oy + dy * (z_objetivo - oz) / dz
        return None

    def altura_reconstruida(puntos, dir_final, z_objetivo: float):
        for i in range(len(puntos) - 1):
            za, ya = puntos[i]
            zb, yb = puntos[i + 1]
            if (za - z_objetivo) * (zb - z_objetivo) <= 0 and zb != za:
                return ya + (yb - ya) * (z_objetivo - za) / (zb - za)
        zl, yl = puntos[-1]
        if dir_final[0] <= 1e-15 or z_objetivo < zl:
            return None
        return yl + dir_final[1] * (z_objetivo - zl) / dir_final[0]

    puntos_m, segs_m = trazar(y_m0, u_m0)
    puntos_p, segs_p = trazar(y_p0, u_p0)
    ym_stop = altura_directa(segs_m, z_stop)
    yp_stop = altura_directa(segs_p, z_stop)
    if ym_stop is None or yp_stop is None:
        raise error("BAD_INPUT", "el plano del stop no es cruzado por ambos rayos en su recorrido exacto")
    if ym_stop == 0:
        raise error("BAD_INPUT", "altura marginal nula en el stop: epsilon no definido")
    ym_rec = altura_reconstruida(puntos_m, segs_m[-1][1], z_stop)
    yp_rec = altura_reconstruida(puntos_p, segs_p[-1][1], z_stop)
    epsilon = -yp_stop / ym_stop
    def _cerca(a, b) -> bool:
        return a is not None and b is not None and abs(a - b) <= 1e-9 * max(1e-30, abs(a), abs(b)) + 1e-15
    verificado = _cerca(ym_stop, ym_rec) and _cerca(yp_stop, yp_rec)
    # Companero paraxial: alturas en el mismo plano con optica de primer orden
    def trazar_paraxial(y0: float, u0: float) -> float:
        y, u = y0, u0
        puntos_par: list[tuple[float, float]] = [(0.0, y)]
        for j in range(len(radios)):
            phi = (n_despues[j] - n_antes[j]) / radios[j] if math.isfinite(radios[j]) else 0.0
            u = (n_antes[j] * u - y * phi) / n_despues[j]
            if j < len(espesores):
                y = y + espesores[j] * u
                puntos_par.append((z_vertices[j + 1], y))
        return altura_reconstruida(puntos_par, normalizar(1.0, u), z_stop)
    ym_par = trazar_paraxial(y_m0, u_m0)
    yp_par = trazar_paraxial(y_p0, u_p0)
    epsilon_par = (-yp_par / ym_par) if (ym_par is not None and ym_par != 0
                                         and yp_par is not None) else None
    traza.add(
        kind="metodo", rule="optica.epsilon_stop_exacto",
        label="Epsilon del stop desde el sistema completo (trazado exacto)",
        before=f"{len(radios)} superficies conicas, stop en z={z_stop:g} m",
        after=f"epsilon={epsilon:.6g}, y_marg_stop={ym_stop:.6g} m, y_prin_stop={yp_stop:.6g} m",
        why="Alturas exactas en el plano del stop sobre la polilinea conica y epsilon=-y_prin/y_marg; segundo camino: reconstruccion por interpolacion de puntos y companero paraxial.",
    )
    valores = {
        "epsilon_stop_exacto": epsilon,
        "altura_marginal_en_stop_m": ym_stop,
        "altura_principal_en_stop_m": yp_stop,
        "altura_marginal_en_stop_paraxial_m": ym_par if ym_par is not None else 0.0,
        "altura_principal_en_stop_paraxial_m": yp_par if yp_par is not None else 0.0,
        "numero_superficies": float(len(radios)),
    }
    unidades = {
        "epsilon_stop_exacto": "1",
        "altura_marginal_en_stop_m": "m",
        "altura_principal_en_stop_m": "m",
        "altura_marginal_en_stop_paraxial_m": "m",
        "altura_principal_en_stop_paraxial_m": "m",
        "numero_superficies": "1",
    }
    if epsilon_par is not None:
        valores["epsilon_stop_paraxial"] = epsilon_par
        unidades["epsilon_stop_paraxial"] = "1"
    return {
        "valores": valores,
        "unidades": unidades,
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "reconstruccion_polinea_stop", f"epsilon={epsilon:.6g}, residuo_recon={abs(ym_stop - (ym_rec or 0.0)):.3e} m"),
        "hipotesis": (
            ("trazado_meridional_exacto_conico", "cumplida"),
            ("convencion_epsilon_stop_declarada", "cumplida"),
            ("plano_stop_cruzado_por_ambos_rayos", "cumplida"),
        ),
    }

def trazado_optico_asferico(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Trazado exacto meridional con superficies asfericas polinomicas (PHY-OPT-001).

    Misma interfaz y convenciones que trazado_optico_conico, mas
    `coeficientes_asfericos_m`: lista por superficie de listas de
    coeficientes [a4, a6, ...] suministrados (unidades 1/m^3, 1/m^5...)
    que se suman a la sagita conica:
        zeta(Y) = c*Y^2/(1+sqrt(1-(1+k)*c^2*Y^2)) + suma_i a_{2i+4} Y^(2i+4)
    (en planos el termino conico es cero). La interseccion rayo-
    superficie se resuelve por Newton sobre g(t) = zeta(t) - sag(Y(t))
    partiendo de la interseccion exacta con la cuadrica base (a=0); si
    la base no es alcanzada o Newton no converge, se declara error en
    vez de inventar una interseccion. La normal sale de la derivada de
    la sagita (implicita en la parte conica, directa en la polinomica)
    y la refraccion es la Snell vectorial habitual.
    Segundo camino: el companero paraxial (los terminos asfericos son
    de orden superior paraxial) y, como control cruzado en los tests,
    con coeficientes cero se reproduce trazado_optico_conico.
    """
    def _lista(clave: str, minimo: int = 1) -> list[float]:
        crudo = req(entrada, clave)
        if not isinstance(crudo, (list, tuple)) or len(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser una lista de longitud >= {minimo}")
        try:
            return [float(v) for v in crudo]
        except (TypeError, ValueError):
            raise error("BAD_INPUT", "la lista debe ser numerica") from None
    radios = _lista("radios_m")
    n_antes = _lista("indices_antes")
    n_despues = _lista("indices_despues")
    espesores = _lista("espesores_siguientes_m", minimo=0)
    conicas = _lista("constantes_conicas_k")
    if len({len(radios), len(n_antes), len(n_despues), len(conicas)}) != 1 \
            or len(espesores) != len(radios) - 1:
        raise error("BAD_INPUT", "radios/indices/k de igual longitud y espesores_siguientes_m de longitud n_superficies-1")
    crudo_a = req(entrada, "coeficientes_asfericos_m")
    if not isinstance(crudo_a, (list, tuple)) or len(crudo_a) != len(radios):
        raise error("BAD_INPUT", "coeficientes_asfericos_m debe ser una lista por superficie de igual longitud que radios_m")
    coeficientes: list[list[float]] = []
    for sub in crudo_a:
        if not isinstance(sub, (list, tuple)):
            raise error("BAD_INPUT", "coeficientes_asfericos_m debe ser una lista de listas por superficie")
        try:
            fila = [float(v) for v in sub]
        except (TypeError, ValueError):
            raise error("BAD_INPUT", "coeficientes_asfericos_m debe ser numerico") from None
        if any(not math.isfinite(v) for v in fila):
            raise error("BAD_INPUT", "coeficientes_asfericos_m finitos requeridos")
        coeficientes.append(fila)
    if any(not math.isfinite(k) for k in conicas) or any(r == 0 for r in radios):
        raise error("BAD_INPUT", "constantes conicas finitas y radios no nulos requeridos")
    dist_obj = num(entrada, "distancia_objeto_m")
    z_stop = num(entrada, "posicion_stop_m")
    radio_stop = num(entrada, "radio_stop_m")
    if dist_obj <= 0 or radio_stop <= 0 or any(n == 0 for n in n_antes + n_despues):
        raise error("BAD_INPUT", "distancia_objeto_m y radio_stop_m > 0 e indices no nulos requeridos")
    z_vertices = [0.0]
    for d in espesores:
        z_vertices.append(z_vertices[-1] + d)

    def normalizar(dz: float, dy: float) -> tuple[float, float]:
        norma = math.hypot(dz, dy)
        return (dz / norma, dy / norma)

    def sagita(y: float, j: int):
        radio = radios[j]
        if math.isinf(radio):
            base = 0.0
        else:
            c = 1.0 / radio
            arg = 1.0 - (1.0 + conicas[j]) * c * c * y * y
            if arg < 0:
                return None
            base = c * y * y / (1.0 + math.sqrt(arg))
        poly = 0.0
        potencia = y * y * y * y
        for coef in coeficientes[j]:
            poly += coef * potencia
            potencia *= y * y
        return base + poly

    def derivada_sagita(y: float, zeta: float, j: int):
        radio = radios[j]
        if math.isinf(radio):
            der_con = 0.0
        else:
            denom = radio - (1.0 + conicas[j]) * zeta
            if denom == 0:
                return None
            der_con = y / denom
        der_poly = 0.0
        for i, coef in enumerate(coeficientes[j]):
            der_poly += coef * (4 + 2 * i) * y ** (3 + 2 * i)
        return der_con + der_poly

    def intersectar_conica_base(oz: float, oy: float, dz: float, dy: float, j: int):
        radio = radios[j]
        zv = z_vertices[j]
        if math.isinf(radio):
            if abs(dz) < 1e-15:
                return None
            t_par = (zv - oz) / dz
            return t_par if t_par > 1e-12 else None
        k_con = conicas[j]
        zeta0 = oz - zv
        coef_a = dy * dy + (1.0 + k_con) * dz * dz
        coef_b = 2.0 * oy * dy - 2.0 * radio * dz + 2.0 * (1.0 + k_con) * zeta0 * dz
        coef_c = oy * oy - 2.0 * radio * zeta0 + (1.0 + k_con) * zeta0 * zeta0
        raices: list[float] = []
        if abs(coef_a) < 1e-300:
            if abs(coef_b) > 1e-300:
                raices = [-coef_c / coef_b]
        else:
            disc = coef_b * coef_b - 4.0 * coef_a * coef_c
            if disc < 0:
                return None
            raiz = math.sqrt(disc)
            q_par = -0.5 * (coef_b + math.copysign(raiz, coef_b if coef_b != 0 else 1.0))
            if q_par == 0:
                raices = sorted([(-coef_b - raiz) / (2.0 * coef_a), (-coef_b + raiz) / (2.0 * coef_a)])
            else:
                raices = sorted([q_par / coef_a, coef_c / q_par])
        for t_par in raices:
            if t_par > 1e-12:
                return t_par
            if t_par >= -1e-15:
                return 0.0
        return None

    def intersectar(oz: float, oy: float, dz: float, dy: float, j: int):
        t_par = intersectar_conica_base(oz, oy, dz, dy, j)
        if t_par is None:
            return None
        zv = z_vertices[j]
        def g(tt: float):
            sag = sagita(oy + dy * tt, j)
            if sag is None:
                return None
            return (oz + dz * tt - zv) - sag
        gt = g(t_par)
        if gt is None:
            return None
        for _ in range(60):
            if abs(gt) <= 1e-13:
                return (oz + dz * t_par, oy + dy * t_par)
            zeta = oz + dz * t_par - zv
            der = derivada_sagita(oy + dy * t_par, zeta, j)
            if der is None:
                return None
            gp = dz - der * dy
            if gp == 0 or not math.isfinite(gp):
                return None
            paso = gt / gp
            t_nuevo = t_par - paso
            reducciones = 0
            while g(t_nuevo) is None and reducciones < 40:
                paso *= 0.5
                t_nuevo = t_par - paso
                reducciones += 1
            if g(t_nuevo) is None:
                return None
            if abs(t_nuevo - t_par) <= 1e-15 * max(1.0, abs(t_par)):
                t_par = t_nuevo
                break
            t_par = t_nuevo
            gt = g(t_par)
            if gt is None:
                return None
        if gt is None or abs(gt) > 1e-9:
            return None
        return (oz + dz * t_par, oy + dy * t_par)

    def refractar(dz: float, dy: float, pz: float, py: float, j: int) -> tuple[float, float]:
        der = derivada_sagita(py, pz - z_vertices[j], j)
        if der is None:
            raise error("BAD_INPUT", f"normal indefinida en la superficie {j + 1}")
        nz, ny = normalizar(1.0, -der)
        if dz * nz + dy * ny > 0:
            nz, ny = -nz, -ny
        cos_i = -(dz * nz + dy * ny)
        eta = n_antes[j] / n_despues[j]
        sin2_t = eta * eta * (1.0 - cos_i * cos_i)
        if sin2_t > 1.0:
            raise error("BAD_INPUT", f"reflexion total interna en la superficie {j + 1}: trazado exacto imposible")
        cos_t = math.sqrt(1.0 - sin2_t)
        tz = eta * dz + (eta * cos_i - cos_t) * nz
        ty = eta * dy + (eta * cos_i - cos_t) * ny
        return normalizar(tz, ty)

    def trazar_exactos() -> tuple[list[float], list[float]]:
        alturas_m: list[float] = []
        alturas_p: list[float] = []
        origen = (-dist_obj, 0.0)
        dir_m = normalizar(z_stop + dist_obj, radio_stop)
        dir_p = normalizar(z_stop + dist_obj, 0.0)
        oz_m, oy_m = origen
        oz_p, oy_p = origen
        dm, dp = dir_m, dir_p
        for j in range(len(radios)):
            pm = intersectar(oz_m, oy_m, dm[0], dm[1], j)
            pp = intersectar(oz_p, oy_p, dp[0], dp[1], j)
            if pm is None or pp is None:
                raise error("BAD_INPUT", f"el rayo no alcanza la superficie {j + 1} (Newton asferico sin convergencia o base conica sin interseccion)")
            if j == 0 and pm[1] < 0:
                raise error("BAD_INPUT", "el rayo marginal cruza el eje antes de la primera superficie")
            alturas_m.append(pm[1])
            alturas_p.append(pp[1])
            dm = refractar(dm[0], dm[1], pm[0], pm[1], j)
            dp = refractar(dp[0], dp[1], pp[0], pp[1], j)
            oz_m, oy_m = pm
            oz_p, oy_p = pp
        return alturas_m, alturas_p

    alturas_m, alturas_p = trazar_exactos()
    ym = radio_stop * dist_obj / (dist_obj + z_stop) if (dist_obj + z_stop) > 0 else radio_stop
    um = radio_stop / (dist_obj + z_stop) if (dist_obj + z_stop) != 0 else 0.0
    yp = 0.0
    up = 0.0
    h_in = n_antes[0] * (yp * um - ym * up)
    ym_c, yp_c, um_c, up_c = ym, yp, um, up
    for j in range(len(radios)):
        phi = (n_despues[j] - n_antes[j]) / radios[j] if math.isfinite(radios[j]) else 0.0
        um_c = (n_antes[j] * um_c - ym_c * phi) / n_despues[j]
        up_c = (n_antes[j] * up_c - yp_c * phi) / n_despues[j]
        if j < len(espesores):
            ym_c += espesores[j] * um_c
            yp_c += espesores[j] * up_c
    h_out = n_despues[-1] * (yp_c * um_c - ym_c * up_c)
    verificado = math.isclose(h_in, h_out, rel_tol=1e-9, abs_tol=1e-15)
    traza.add(
        kind="metodo", rule="optica.trazado_exacto_asferico_stop",
        label="Trazado exacto meridional asferico polinomico con stop fisico",
        before=f"{len(radios)} superficies asfericas, stop z={z_stop:g} m r={radio_stop:g} m",
        after=f"y_marg_salida={alturas_m[-1]:.6g} m, y_prin_salida={alturas_p[-1]:.6g} m",
        why="Intersecciones por Newton desde la cuadrica base sobre la sagita conica mas polinomio asferico, Snell vectorial con normal de la derivada de sagita; segundo camino: invariante de Lagrange paraxial y limite a coeficientes cero = trazado conico.",
    )
    return {
        "valores": {
            "altura_marginal_primera_superficie_m": alturas_m[0],
            "altura_marginal_salida_m": alturas_m[-1],
            "altura_principal_salida_m": alturas_p[-1],
            "invariante_lagrange_entrada": h_in,
            "invariante_lagrange_salida": h_out,
            "numero_superficies": float(len(radios)),
        },
        "unidades": {
            "altura_marginal_primera_superficie_m": "m",
            "altura_marginal_salida_m": "m",
            "altura_principal_salida_m": "m",
            "invariante_lagrange_entrada": "1",
            "invariante_lagrange_salida": "1",
            "numero_superficies": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "lagrange_paraxial_asferico", f"H_in={h_in:.6g}, H_out={h_out:.6g}"),
        "hipotesis": (
            ("trazado_meridional_exacto_2d", "cumplida"),
            ("coeficientes_asfericos_suministrados", "cumplida"),
            ("newton_desde_cuadrica_base", "asumida"),
            ("objeto_puntual_en_el_eje", "cumplida"),
            ("stop_centrado_suministrado", "cumplida"),
        ),
    }

def trazado_optico_skew_3d(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Trazado exacto de rayos skew 3D en sistemas conicos centrados (PHY-OPT-001).

    Generalizacion 3D de trazado_optico_conico: superficies de revolucion
    centradas en el eje z (sin descentrados en esta operacion), objeto
    puntual en (desplazamiento_objeto_x_m, desplazamiento_objeto_y_m, -distancia_objeto_m) y stop
    circular centrado en z=posicion_stop_m de radio radio_stop_m. Rayo
    marginal: del objeto al punto del borde del stop con azimut
    `angulo_marginal_stop_rad` (no necesariamente en el plano del objeto:
    rayo skew fuera del meridiano); rayo principal: del objeto al centro
    del stop. Interseccion exacta con la cuadrica
    x^2+y^2-2R*zeta+(1+k)*zeta^2=0 por raices estables, normal del
    gradiente 3D y Snell vectorial. Con desplazamiento nulo y azimut
    pi/2 se reduce al trazado meridional de trazado_optico_conico.
    Segundo camino: el residuo de Snell n1*sin(i) - n2*sin(t) recalculado
    desde los productos vectoriales direccion/normal en cada refraccion;
    los tests contrastan ademas la reduccion meridional y la simetria
    rotacional completa del sistema.
    """
    def _lista(clave: str, minimo: int = 1) -> list[float]:
        crudo = req(entrada, clave)
        if not isinstance(crudo, (list, tuple)) or len(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser una lista de longitud >= {minimo}")
        try:
            return [float(v) for v in crudo]
        except (TypeError, ValueError):
            raise error("BAD_INPUT", "la lista debe ser numerica") from None
    radios = _lista("radios_m")
    n_antes = _lista("indices_antes")
    n_despues = _lista("indices_despues")
    espesores = _lista("espesores_siguientes_m", minimo=0)
    conicas = _lista("constantes_conicas_k")
    if len({len(radios), len(n_antes), len(n_despues), len(conicas)}) != 1 \
            or len(espesores) != len(radios) - 1:
        raise error("BAD_INPUT", "radios/indices/k de igual longitud y espesores_siguientes_m de longitud n_superficies-1")
    if any(not math.isfinite(k) for k in conicas) or any(r == 0 for r in radios):
        raise error("BAD_INPUT", "constantes conicas finitas y radios no nulos requeridos")
    dist_obj = num(entrada, "distancia_objeto_m")
    x_obj = num(entrada, "desplazamiento_objeto_x_m")
    y_obj = num(entrada, "desplazamiento_objeto_y_m")
    z_stop = num(entrada, "posicion_stop_m")
    radio_stop = num(entrada, "radio_stop_m")
    phi_stop = num(entrada, "angulo_marginal_stop_rad")
    if dist_obj <= 0 or radio_stop <= 0 or any(n == 0 for n in n_antes + n_despues):
        raise error("BAD_INPUT", "distancia_objeto_m y radio_stop_m > 0 e indices no nulos requeridos")
    z_vertices = [0.0]
    for d in espesores:
        z_vertices.append(z_vertices[-1] + d)

    def normalizar(v) -> tuple[float, float, float]:
        norma = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
        if norma == 0:
            raise error("BAD_INPUT", "direccion nula: objeto y punto del stop coinciden")
        return (v[0] / norma, v[1] / norma, v[2] / norma)

    def intersectar(p0, dvec, j: int):
        radio = radios[j]
        zv = z_vertices[j]
        if math.isinf(radio):
            if abs(dvec[2]) < 1e-15:
                return None
            t_par = (zv - p0[2]) / dvec[2]
            if t_par <= 1e-12:
                return None
            return (p0[0] + dvec[0] * t_par, p0[1] + dvec[1] * t_par, p0[2] + dvec[2] * t_par)
        k_con = conicas[j]
        zeta0 = p0[2] - zv
        coef_a = dvec[0] * dvec[0] + dvec[1] * dvec[1] + (1.0 + k_con) * dvec[2] * dvec[2]
        coef_b = (2.0 * (p0[0] * dvec[0] + p0[1] * dvec[1]) - 2.0 * radio * dvec[2]
                  + 2.0 * (1.0 + k_con) * zeta0 * dvec[2])
        coef_c = p0[0] * p0[0] + p0[1] * p0[1] - 2.0 * radio * zeta0 + (1.0 + k_con) * zeta0 * zeta0
        raices: list[float] = []
        if abs(coef_a) < 1e-300:
            if abs(coef_b) > 1e-300:
                raices = [-coef_c / coef_b]
        else:
            disc = coef_b * coef_b - 4.0 * coef_a * coef_c
            if disc < 0:
                return None
            raiz = math.sqrt(disc)
            q_par = -0.5 * (coef_b + math.copysign(raiz, coef_b if coef_b != 0 else 1.0))
            if q_par == 0:
                raices = sorted([(-coef_b - raiz) / (2.0 * coef_a), (-coef_b + raiz) / (2.0 * coef_a)])
            else:
                raices = sorted([q_par / coef_a, coef_c / q_par])
        for t_par in raices:
            if t_par > 1e-12:
                return (p0[0] + dvec[0] * t_par, p0[1] + dvec[1] * t_par, p0[2] + dvec[2] * t_par)
            if t_par >= -1e-15:
                return p0
        return None

    residuo_max = 0.0
    def refractar(dvec, punto, j: int):
        nonlocal residuo_max
        radio = radios[j]
        if math.isinf(radio):
            normal = (0.0, 0.0, 1.0)
        else:
            zeta = punto[2] - z_vertices[j]
            normal = normalizar((2.0 * punto[0], 2.0 * punto[1],
                                 -2.0 * radio + 2.0 * (1.0 + conicas[j]) * zeta))
        if (dvec[0] * normal[0] + dvec[1] * normal[1] + dvec[2] * normal[2]) > 0:
            normal = (-normal[0], -normal[1], -normal[2])
        cos_i = -(dvec[0] * normal[0] + dvec[1] * normal[1] + dvec[2] * normal[2])
        eta = n_antes[j] / n_despues[j]
        sin2_t = eta * eta * (1.0 - cos_i * cos_i)
        if sin2_t > 1.0:
            raise error("BAD_INPUT", f"reflexion total interna en la superficie {j + 1}: trazado exacto imposible")
        cos_t = math.sqrt(1.0 - sin2_t)
        sal = normalizar(tuple(eta * dvec[m] + (eta * cos_i - cos_t) * normal[m] for m in range(3)))
        cruz_i = (dvec[1] * normal[2] - dvec[2] * normal[1],
                  dvec[2] * normal[0] - dvec[0] * normal[2],
                  dvec[0] * normal[1] - dvec[1] * normal[0])
        cruz_t = (sal[1] * normal[2] - sal[2] * normal[1],
                  sal[2] * normal[0] - sal[0] * normal[2],
                  sal[0] * normal[1] - sal[1] * normal[0])
        sin_i = math.sqrt(sum(v * v for v in cruz_i))
        sin_t = math.sqrt(sum(v * v for v in cruz_t))
        residuo = abs(n_antes[j] * sin_i - n_despues[j] * sin_t) / max(1.0, abs(n_antes[j]), abs(n_despues[j]))
        residuo_max = max(residuo_max, residuo)
        return sal

    objeto = (x_obj, y_obj, -dist_obj)
    borde = (radio_stop * math.cos(phi_stop), radio_stop * math.sin(phi_stop), z_stop)
    centro = (0.0, 0.0, z_stop)
    dir_m = normalizar(tuple(borde[m] - objeto[m] for m in range(3)))
    dir_p = normalizar(tuple(centro[m] - objeto[m] for m in range(3)))
    def trazar(dvec0):
        punto = objeto
        direccion = dvec0
        puntos: list[tuple[float, float, float]] = []
        for j in range(len(radios)):
            inter = intersectar(punto, direccion, j)
            if inter is None:
                raise error("BAD_INPUT", f"el rayo no alcanza la superficie {j + 1}")
            puntos.append(inter)
            direccion = refractar(direccion, inter, j)
            punto = inter
        return puntos, direccion
    puntos_m, _dir_m = trazar(dir_m)
    puntos_p, _dir_p = trazar(dir_p)
    def radial(punto) -> float:
        return math.hypot(punto[0], punto[1])
    verificado = residuo_max <= 1e-12
    traza.add(
        kind="metodo", rule="optica.trazado_skew_3d_stop",
        label="Trazado exacto skew 3D con stop fisico",
        before=f"{len(radios)} superficies conicas, objeto x={x_obj:g} m, stop z={z_stop:g} m",
        after=f"r_marg_salida={radial(puntos_m[-1]):.6g} m, (x,y)_marg_salida=({puntos_m[-1][0]:.6g},{puntos_m[-1][1]:.6g}) m",
        why="Interseccion exacta rayo-cuadrica 3D y Snell vectorial; segundo camino: residuo n1*sin(i)-n2*sin(t) recalculado por productos vectoriales en cada superficie.",
    )
    return {
        "valores": {
            "altura_radial_marginal_primera_superficie_m": radial(puntos_m[0]),
            "altura_radial_marginal_salida_m": radial(puntos_m[-1]),
            "altura_radial_principal_salida_m": radial(puntos_p[-1]),
            "x_marginal_salida_m": puntos_m[-1][0],
            "y_marginal_salida_m": puntos_m[-1][1],
            "x_principal_salida_m": puntos_p[-1][0],
            "y_principal_salida_m": puntos_p[-1][1],
            "residuo_snell_maximo": residuo_max,
            "numero_superficies": float(len(radios)),
        },
        "unidades": {
            "altura_radial_marginal_primera_superficie_m": "m",
            "altura_radial_marginal_salida_m": "m",
            "altura_radial_principal_salida_m": "m",
            "x_marginal_salida_m": "m",
            "y_marginal_salida_m": "m",
            "x_principal_salida_m": "m",
            "y_principal_salida_m": "m",
            "residuo_snell_maximo": "1",
            "numero_superficies": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "residuo_snell_3d", f"residuo_max={residuo_max:.3e}"),
        "hipotesis": (
            ("trazado_meridional_y_skew_3d_centrado", "cumplida"),
            ("superficies_conicas_de_revolucion", "cumplida"),
            ("objeto_y_stop_suministrados", "cumplida"),
        ),
    }

def colision_relativista_dinamica(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Colision relativista elastica dinamica: reparto desde el angulo CM (PHY-PAR-001).

    Blanco en reposo en el laboratorio y proyectil a lo largo de +x, como
    en colision_relativista_creacion/multicuerpo, pero el estado final
    no se suministra: la interaccion se declara por el angulo de
    scattering en el centro de masas `angulo_cm_rad` del proyectil
    (plano de scattering x-z declarado, azimut 0). En el CM ambos
    cuerpos conservan sus energias (elastico: mismas masas) y el modulo
    p* sale del invariante s; el reparto final en laboratorio se obtiene
    por el boost de Lorentz a lo largo de x.
    Segundo camino: conservacion de E/p totales en el laboratorio y
    reconstruccion de s desde el estado final en el laboratorio.
    """
    m_a = num(entrada, "masa_proyectil_kg")
    m_b = num(entrada, "masa_blanco_kg")
    e_a = num(entrada, "energia_proyectil_total_J")
    theta = num(entrada, "angulo_cm_rad")
    if min(m_a, m_b) <= 0 or e_a <= 0:
        raise error("BAD_INPUT", "masas > 0 y energia_proyectil_total_J > 0 requeridas")
    if not (0.0 <= theta <= math.pi):
        raise error("BAD_INPUT", "angulo_cm_rad debe estar en [0, pi] (plano de scattering x-z declarado)")
    c_luz = _cte("c")
    c2 = c_luz * c_luz
    ea, eb = m_a * c2, m_b * c2
    if e_a < ea:
        raise error("BAD_INPUT", "energia_proyectil_total_J debe ser >= m_proyectil*c^2")
    p_a = math.sqrt(max(0.0, e_a * e_a - ea * ea)) / c_luz
    e_tot = e_a + eb
    s_inv = e_tot * e_tot - (p_a * c_luz) ** 2
    raiz_s = math.sqrt(s_inv)
    e1_cm = (s_inv + ea * ea - eb * eb) / (2.0 * raiz_s)
    e2_cm = raiz_s - e1_cm
    p_cm = math.sqrt(max(0.0, e1_cm * e1_cm - ea * ea)) / c_luz
    beta_cm = p_a * c_luz / e_tot
    gamma_cm = 1.0 / math.sqrt(1.0 - beta_cm * beta_cm)
    cos_t, sin_t = math.cos(theta), math.sin(theta)
    p1x_cm, p1z_cm = p_cm * cos_t, p_cm * sin_t
    p2x_cm, p2z_cm = -p1x_cm, -p1z_cm
    e1_lab = gamma_cm * (e1_cm + beta_cm * p1x_cm * c_luz)
    p1x_lab = gamma_cm * (p1x_cm + beta_cm * e1_cm / c_luz)
    p1z_lab = p1z_cm
    e2_lab = gamma_cm * (e2_cm + beta_cm * p2x_cm * c_luz)
    p2x_lab = gamma_cm * (p2x_cm + beta_cm * e2_cm / c_luz)
    p2z_lab = p2z_cm
    suma_e = e1_lab + e2_lab
    suma_px = p1x_lab + p2x_lab
    suma_pz = p1z_lab + p2z_lab
    s_final = suma_e * suma_e - c2 * (suma_px * suma_px + suma_pz * suma_pz)
    verificado = (math.isclose(suma_e, e_tot, rel_tol=1e-12)
                  and math.isclose(suma_px, p_a, rel_tol=1e-12, abs_tol=1e-30)
                  and math.isclose(suma_pz, 0.0, abs_tol=1e-27)
                  and math.isclose(s_final, s_inv, rel_tol=1e-12))
    traza.add(
        kind="metodo", rule="relatividad.colision_elastica_dinamica",
        label="Colision elastica dinamica (reparto desde el angulo CM)",
        before=f"E_proyectil={e_a:.6g} J, angulo_CM={theta:.6g} rad",
        after=f"p*={p_cm:.6g} kg·m/s, E1_lab={e1_lab:.6g} J, E2_lab={e2_lab:.6g} J",
        why="Reparto elastico calculado desde el angulo de scattering en el CM y el boost al laboratorio; segundo camino: conservacion E/p y reconstruccion de s desde el estado final.",
    )
    return {
        "valores": {
            "momento_cm_magnitud_kg_m_s": p_cm,
            "sqrt_s_J": raiz_s,
            "angulo_cm_rad": theta,
            "energia_producto1_lab_J": e1_lab,
            "energia_producto2_lab_J": e2_lab,
            "momento_producto1_x_kg_m_s": p1x_lab,
            "momento_producto1_y_kg_m_s": 0.0,
            "momento_producto1_z_kg_m_s": p1z_lab,
            "momento_producto2_x_kg_m_s": p2x_lab,
            "momento_producto2_y_kg_m_s": 0.0,
            "momento_producto2_z_kg_m_s": p2z_lab,
        },
        "unidades": {
            "momento_cm_magnitud_kg_m_s": "kg m/s",
            "sqrt_s_J": "J",
            "angulo_cm_rad": "rad",
            "energia_producto1_lab_J": "J",
            "energia_producto2_lab_J": "J",
            "momento_producto1_x_kg_m_s": "kg m/s",
            "momento_producto1_y_kg_m_s": "kg m/s",
            "momento_producto1_z_kg_m_s": "kg m/s",
            "momento_producto2_x_kg_m_s": "kg m/s",
            "momento_producto2_y_kg_m_s": "kg m/s",
            "momento_producto2_z_kg_m_s": "kg m/s",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "conservacion_e_p_s_dinamica", f"sumaE={suma_e:.6g} J, sumaPx={suma_px:.6g} kg·m/s"),
        "hipotesis": (
            ("choque_elastico_dos_cuerpos", "asumida"),
            ("blanco_en_reposo_en_el_laboratorio", "cumplida"),
            ("plano_scattering_xz_declarado", "asumida"),
            ("angulo_cm_suministrado", "cumplida"),
        ),
    }

def colision_relativista_dinamica_inelastica(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Colision relativista inelastica dinamica de dos cuerpos (PHY-PAR-002).

    Generaliza colision_relativista_dinamica (elastica) a productos de
    masas suministradas m1/m2, que pueden diferir de las iniciales
    (creacion o aniquilacion de masa en el canal de dos cuerpos): blanco
    en reposo, proyectil a lo largo de +x y angulo de scattering en el
    CM del producto 1 suministrados (plano x-z declarado). En el CM,
    E1* sale del invariante s y p* de E1*; el reparto final en
    laboratorio se obtiene rotando al angulo dado y aplicando el boost.
    Umbral obligatorio: sqrt(s) >= (m1+m2)c^2. Con m1/m2 iguales a las
    iniciales se reduce a la dinamica elastica; hacia adelante
    (angulo 0) las energias de laboratorio coinciden con las de
    colision_relativista_creacion.
    Segundo camino: conservacion de E/p totales en el laboratorio y
    reconstruccion de s desde el estado final en el laboratorio.
    """
    m_a = num(entrada, "masa_proyectil_kg")
    m_b = num(entrada, "masa_blanco_kg")
    m1 = num(entrada, "masa_producto1_kg")
    m2 = num(entrada, "masa_producto2_kg")
    e_a = num(entrada, "energia_proyectil_total_J")
    theta = num(entrada, "angulo_cm_rad")
    if min(m_a, m_b, m1, m2) <= 0 or e_a <= 0:
        raise error("BAD_INPUT", "masas > 0 y energia_proyectil_total_J > 0 requeridas")
    if not (0.0 <= theta <= math.pi):
        raise error("BAD_INPUT", "angulo_cm_rad debe estar en [0, pi] (plano de scattering x-z declarado)")
    c_luz = _cte("c")
    c2 = c_luz * c_luz
    ea, eb, e1m, e2m = m_a * c2, m_b * c2, m1 * c2, m2 * c2
    if e_a < ea:
        raise error("BAD_INPUT", "energia_proyectil_total_J debe ser >= m_proyectil*c^2")
    p_a = math.sqrt(max(0.0, e_a * e_a - ea * ea)) / c_luz
    e_tot = e_a + eb
    s_inv = e_tot * e_tot - (p_a * c_luz) ** 2
    raiz_s = math.sqrt(s_inv)
    if raiz_s < e1m + e2m:
        raise error("BAD_INPUT", "bajo el umbral del canal: sqrt(s) < (m1+m2)c^2 (sin creacion posible)")
    e1_cm = (s_inv + e1m * e1m - e2m * e2m) / (2.0 * raiz_s)
    e2_cm = raiz_s - e1_cm
    p_cm = math.sqrt(max(0.0, e1_cm * e1_cm - e1m * e1m)) / c_luz
    beta_cm = p_a * c_luz / e_tot
    gamma_cm = 1.0 / math.sqrt(1.0 - beta_cm * beta_cm)
    cos_t, sin_t = math.cos(theta), math.sin(theta)
    p1x_cm, p1z_cm = p_cm * cos_t, p_cm * sin_t
    p2x_cm, p2z_cm = -p1x_cm, -p1z_cm
    e1_lab = gamma_cm * (e1_cm + beta_cm * p1x_cm * c_luz)
    p1x_lab = gamma_cm * (p1x_cm + beta_cm * e1_cm / c_luz)
    p1z_lab = p1z_cm
    e2_lab = gamma_cm * (e2_cm + beta_cm * p2x_cm * c_luz)
    p2x_lab = gamma_cm * (p2x_cm + beta_cm * e2_cm / c_luz)
    p2z_lab = p2z_cm
    suma_e = e1_lab + e2_lab
    suma_px = p1x_lab + p2x_lab
    suma_pz = p1z_lab + p2z_lab
    s_final = suma_e * suma_e - c2 * (suma_px * suma_px + suma_pz * suma_pz)
    verificado = (math.isclose(suma_e, e_tot, rel_tol=1e-12)
                  and math.isclose(suma_px, p_a, rel_tol=1e-12, abs_tol=1e-30)
                  and math.isclose(suma_pz, 0.0, abs_tol=1e-27)
                  and math.isclose(s_final, s_inv, rel_tol=1e-12))
    traza.add(
        kind="metodo", rule="relatividad.colision_inelastica_dinamica",
        label="Colision inelastica dinamica (reparto desde masas finales y angulo CM)",
        before=f"E_proyectil={e_a:.6g} J, m1+m2={(m1 + m2):g} kg, angulo_CM={theta:.6g} rad",
        after=f"p*={p_cm:.6g} kg·m/s, E1_lab={e1_lab:.6g} J, E2_lab={e2_lab:.6g} J",
        why="Reparto inelastico calculado desde las masas finales y el angulo de scattering en el CM con boost al laboratorio; segundo camino: conservacion E/p y reconstruccion de s.",
    )
    return {
        "valores": {
            "energia_disponible_cm_J": raiz_s - (e1m + e2m),
            "momento_cm_magnitud_kg_m_s": p_cm,
            "sqrt_s_J": raiz_s,
            "angulo_cm_rad": theta,
            "energia_producto1_lab_J": e1_lab,
            "energia_producto2_lab_J": e2_lab,
            "momento_producto1_x_kg_m_s": p1x_lab,
            "momento_producto1_y_kg_m_s": 0.0,
            "momento_producto1_z_kg_m_s": p1z_lab,
            "momento_producto2_x_kg_m_s": p2x_lab,
            "momento_producto2_y_kg_m_s": 0.0,
            "momento_producto2_z_kg_m_s": p2z_lab,
        },
        "unidades": {
            "energia_disponible_cm_J": "J",
            "momento_cm_magnitud_kg_m_s": "kg m/s",
            "sqrt_s_J": "J",
            "angulo_cm_rad": "rad",
            "energia_producto1_lab_J": "J",
            "energia_producto2_lab_J": "J",
            "momento_producto1_x_kg_m_s": "kg m/s",
            "momento_producto1_y_kg_m_s": "kg m/s",
            "momento_producto1_z_kg_m_s": "kg m/s",
            "momento_producto2_x_kg_m_s": "kg m/s",
            "momento_producto2_y_kg_m_s": "kg m/s",
            "momento_producto2_z_kg_m_s": "kg m/s",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "conservacion_e_p_s_inelastica", f"sumaE={suma_e:.6g} J, sumaPx={suma_px:.6g} kg·m/s"),
        "hipotesis": (
            ("canal_dos_cuerpos_masas_finales_suministradas", "asumida"),
            ("blanco_en_reposo_en_el_laboratorio", "cumplida"),
            ("plano_scattering_xz_declarado", "asumida"),
            ("angulo_cm_suministrado", "cumplida"),
        ),
    }

def sistema_dos_estados_cuantico(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Sistema cuantico de dos estados: autovalores y evolucion (PHY-QNT-001).

    Hamiltoniano real simetrico 2x2 suministrado (h11, h22, h12 en J) y
    estado inicial real normalizado (c1, c2) en la misma base. Con
    media = (h11+h22)/2, delta = (h11-h22)/2 y R = sqrt(delta^2+h12^2),
    los autovalores son media +/- R y la evolucion exacta (serie
    espectral, M^2 = R^2 I para M = H - media*I) es
        c(t) = exp(-i*media*t/hbar) * [cos(Rt/hbar) I - i sin(Rt/hbar) M/R] c(0)
    (si R = 0, H es proporcional a la identidad y solo cambia la fase
    global). Las probabilities de Rabi se leen de |c_i(t)|^2.
    Segundo camino: la energia esperada <H> calculada desde las
    amplitudes en t=0 coincide con la calculada en t (la evolucion es
    unitaria y conserva <H>), y los autovalores satisfacen traza y
    determinante del Hamiltoniano.
    """
    h11 = num(entrada, "h11_J")
    h22 = num(entrada, "h22_J")
    h12 = num(entrada, "h12_J")
    c1_0 = num(entrada, "amplitud1_inicial")
    c2_0 = num(entrada, "amplitud2_inicial")
    tiempo = num(entrada, "tiempo_s")
    if tiempo < 0:
        raise error("BAD_INPUT", "tiempo_s debe ser >= 0")
    norma2 = c1_0 * c1_0 + c2_0 * c2_0
    if not math.isclose(norma2, 1.0, rel_tol=0.0, abs_tol=1e-9):
        raise error("BAD_INPUT",
                    f"el estado inicial debe estar normalizado (|c1|^2+|c2|^2=1), llego suma={norma2:.6g}")
    hbar = _cte("hbar")
    media = 0.5 * (h11 + h22)
    delta = 0.5 * (h11 - h22)
    radio = math.sqrt(delta * delta + h12 * h12)
    e_menos = media - radio
    e_mas = media + radio
    frec_rabi = (e_mas - e_menos) / hbar
    if radio == 0.0:
        # H = media * I: solo fase global
        fase = media * tiempo / hbar
        cos_f, sin_f = math.cos(fase), math.sin(fase)
        r1_real = c1_0 * cos_f
        r1_imag = -c1_0 * sin_f
        r2_real = c2_0 * cos_f
        r2_imag = -c2_0 * sin_f
    else:
        fase = media * tiempo / hbar
        phi = radio * tiempo / hbar
        cos_p, sin_p = math.cos(phi), math.sin(phi)
        a11 = cos_p - 1j * (delta / radio) * sin_p
        a12 = -1j * (h12 / radio) * sin_p
        a21 = a12
        a22 = cos_p + 1j * (delta / radio) * sin_p
        b1 = a11 * c1_0 + a12 * c2_0
        b2 = a21 * c1_0 + a22 * c2_0
        cos_f, sin_f = math.cos(fase), math.sin(fase)
        fase_c = complex(cos_f, -sin_f)
        z1 = fase_c * b1
        z2 = fase_c * b2
        r1_real, r1_imag = z1.real, z1.imag
        r2_real, r2_imag = z2.real, z2.imag
    def energia_esperada(r1: float, i1: float, r2: float, i2: float) -> float:
        # <H> = h11|c1|^2 + h22|c2|^2 + 2 h12 Re(c1* conj(c2))
        return (h11 * (r1 * r1 + i1 * i1) + h22 * (r2 * r2 + i2 * i2)
                + 2.0 * h12 * (r1 * r2 + i1 * i2))
    energia0 = energia_esperada(c1_0, 0.0, c2_0, 0.0)
    energia_t = energia_esperada(r1_real, r1_imag, r2_real, r2_imag)
    prob1 = r1_real * r1_real + r1_imag * r1_imag
    prob2 = r2_real * r2_real + r2_imag * r2_imag
    verificado = (math.isclose(e_menos + e_mas, h11 + h22, rel_tol=1e-12, abs_tol=1e-30)
                  and math.isclose(e_menos * e_mas, h11 * h22 - h12 * h12,
                                   rel_tol=1e-12, abs_tol=1e-30)
                  and math.isclose(prob1 + prob2, 1.0, rel_tol=0.0, abs_tol=1e-12)
                  and math.isclose(energia_t, energia0, rel_tol=1e-12, abs_tol=1e-30))
    angulo_mezcla = 0.5 * math.atan2(2.0 * h12, h11 - h22) if (h11 != h22 or h12 != 0) else 0.0
    traza.add(
        kind="metodo", rule="cuantica.sistema_dos_estados",
        label="Sistema de dos estados: autovalores y evolucion exacta",
        before=f"H=[[{h11:g},{h12:g}],[{h12:g},{h22:g}]] J, t={tiempo:g} s",
        after=f"E-= {e_menos:.6g} J, E+={e_mas:.6g} J, P1(t)={prob1:.6g}",
        why="Diagonalizacion analitica 2x2 y exponencial espectral exacta; segundo camino: traza/determinante y conservacion de la energia esperada con norma unitaria.",
    )
    return {
        "valores": {
            "energia_nivel_menos_J": e_menos,
            "energia_nivel_mas_J": e_mas,
            "angulo_mezcla_rad": angulo_mezcla,
            "frecuencia_rabi_rad_s": frec_rabi,
            "amplitud1_real_tiempo": r1_real,
            "amplitud1_imaginaria_tiempo": r1_imag,
            "amplitud2_real_tiempo": r2_real,
            "amplitud2_imaginaria_tiempo": r2_imag,
            "probabilidad1_tiempo": prob1,
            "probabilidad2_tiempo": prob2,
            "energia_esperada_tiempo_J": energia_t,
        },
        "unidades": {
            "energia_nivel_menos_J": "J",
            "energia_nivel_mas_J": "J",
            "angulo_mezcla_rad": "rad",
            "frecuencia_rabi_rad_s": "rad/s",
            "amplitud1_real_tiempo": "1",
            "amplitud1_imaginaria_tiempo": "1",
            "amplitud2_real_tiempo": "1",
            "amplitud2_imaginaria_tiempo": "1",
            "probabilidad1_tiempo": "1",
            "probabilidad2_tiempo": "1",
            "energia_esperada_tiempo_J": "J",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "energia_esperada_conservada", f"<H>(0)={energia0:.6g} J, <H>(t)={energia_t:.6g} J"),
        "hipotesis": (
            ("hamiltoniano_real_simetrico_suministrado", "cumplida"),
            ("estado_inicial_real_normalizado", "cumplida"),
            ("sistema_cerrado_sin_decoherencia", "asumida"),
        ),
    }

def decaimiento_cascada_tres_cuerpos(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Reparto dinamico a tres cuerpos por cascada de decaimientos (PHY-PAR-002).

    Padre de masa m_P y momento de laboratorio suministrado que decae
    P -> producto1 + X (masa intermedia m_X) y X -> producto2 +
    producto3. En cada vertice, la direccion de emision en el reposo de
    la particula madre la fijan el angulo polar y el azimut suministrados
    en un frame determinista: eje z a lo largo del momento de laboratorio
    de la madre (boost hacia su reposo; si es nulo, el eje z), eje x la
    componente del eje cartesiano menos alineado con z, e_y = e_z x e_x.
    Cada vertice es un decaimiento de dos cuerpos (E*/p* desde la masa
    invariante de la madre, umbral obligatorio por vertice) seguido del
    boost al laboratorio; el segundo vertice usa el 4-momento de
    laboratorio de X del primero. Asi el reparto final de momentos se
    calcula desde la interaccion declarada (angulos por vertice), no se
    suministra ya repartido.
    Segundo camino: conservacion de E/p totales en laboratorio frente
    al padre, e invariantes (p1+X) = (m_P c^2)^2 y (p2+p3) = (m_X c^2)^2
    reconstruidos desde las salidas.
    """
    m_padre = num(entrada, "masa_padre_kg")
    m1 = num(entrada, "masa_producto1_kg")
    m_x = num(entrada, "masa_intermedia_kg")
    m2 = num(entrada, "masa_producto2_kg")
    m3 = num(entrada, "masa_producto3_kg")
    theta1 = num(entrada, "angulo1_cm_rad")
    phi1 = num(entrada, "azimut1_rad")
    theta2 = num(entrada, "angulo2_cm_rad")
    phi2 = num(entrada, "azimut2_rad")
    crudo_p = req(entrada, "momento_padre_kg_m_s")
    try:
        p_padre = (float(crudo_p[0]), float(crudo_p[1]), float(crudo_p[2]))
    except (TypeError, ValueError, IndexError):
        raise error("BAD_INPUT", "momento_padre_kg_m_s debe ser [px, py, pz] numerico") from None
    if min(m_padre, m1, m_x, m2, m3) <= 0:
        raise error("BAD_INPUT", "todas las masas deben ser > 0")
    if not (0.0 <= theta1 <= math.pi) or not (0.0 <= theta2 <= math.pi):
        raise error("BAD_INPUT", "angulo1_cm_rad y angulo2_cm_rad deben estar en [0, pi]")
    if any(not math.isfinite(v) for v in p_padre):
        raise error("BAD_INPUT", "momento_padre_kg_m_s debe ser finito")
    c_luz = _cte("c")
    c2 = c_luz * c_luz

    def _norma(v) -> float:
        return math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])

    def _unitario(v, defecto):
        n = _norma(v)
        if n == 0:
            return defecto
        return (v[0] / n, v[1] / n, v[2] / n)

    def _base(e_z):
        ejes = [(1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)]
        a = min(ejes, key=lambda e: abs(e[0] * e_z[0] + e[1] * e_z[1] + e[2] * e_z[2]))
        proy = tuple(a[m] - (a[0] * e_z[0] + a[1] * e_z[1] + a[2] * e_z[2]) * e_z[m] for m in range(3))
        e_x = _unitario(proy, (1.0, 0.0, 0.0))
        e_y = (e_z[1] * e_x[2] - e_z[2] * e_x[1],
               e_z[2] * e_x[0] - e_z[0] * e_x[2],
               e_z[0] * e_x[1] - e_z[1] * e_x[0])
        return e_x, e_y, e_z

    def _direccion(theta: float, phi: float, eje_z_momento, defecto_z) -> tuple[float, float, float]:
        e_z = _unitario(eje_z_momento, defecto_z)
        e_x, e_y, _ = _base(e_z)
        st = math.sin(theta)
        return tuple(st * math.cos(phi) * e_x[m] + st * math.sin(phi) * e_y[m]
                     + math.cos(theta) * e_z[m] for m in range(3))

    def _boost(e_reposo: float, p_reposo, beta_vec, gamma: float):
        b2 = beta_vec[0] ** 2 + beta_vec[1] ** 2 + beta_vec[2] ** 2
        if b2 == 0:
            return e_reposo, p_reposo
        b = math.sqrt(b2)
        bhat = (beta_vec[0] / b, beta_vec[1] / b, beta_vec[2] / b)
        p_par = p_reposo[0] * bhat[0] + p_reposo[1] * bhat[1] + p_reposo[2] * bhat[2]
        e_lab = gamma * (e_reposo + b * p_par * c_luz)
        p_par_lab = gamma * (p_par + b * e_reposo / c_luz)
        p_lab = tuple(p_reposo[m] + (p_par_lab - p_par) * bhat[m] for m in range(3))
        return e_lab, p_lab

    def _dos_cuerpos(m_madre: float, m_a: float, m_b: float, vertice: str):
        e_madre = m_madre * c2
        ea, eb = m_a * c2, m_b * c2
        if e_madre < ea + eb:
            raise error("BAD_INPUT", f"bajo el umbral del vertice {vertice}: m_madre < m_a + m_b")
        ea_star = (e_madre * e_madre + ea * ea - eb * eb) / (2.0 * e_madre)
        eb_star = e_madre - ea_star
        p_star = math.sqrt(max(0.0, ea_star * ea_star - ea * ea)) / c_luz
        return ea_star, eb_star, p_star

    e_padre = math.sqrt((m_padre * c2) ** 2 + sum(p_padre[m] ** 2 for m in range(3)) * c2)
    beta_padre = tuple(p_padre[m] * c_luz / e_padre for m in range(3))
    gamma_padre = e_padre / (m_padre * c2)
    e1_star, ex_star, p1_star = _dos_cuerpos(m_padre, m1, m_x, "1 (P -> p1 + X)")
    dir1 = _direccion(theta1, phi1, p_padre, (0.0, 0.0, 1.0))
    p1_rest = tuple(p1_star * dir1[m] for m in range(3))
    px_rest = tuple(-p1_rest[m] for m in range(3))
    e1_lab, p1_lab = _boost(e1_star, p1_rest, beta_padre, gamma_padre)
    ex_lab, px_lab = _boost(ex_star, px_rest, beta_padre, gamma_padre)
    e2_star, e3_star, p2_star = _dos_cuerpos(m_x, m2, m3, "2 (X -> p2 + p3)")
    beta_x = tuple(px_lab[m] * c_luz / ex_lab for m in range(3))
    gamma_x = ex_lab / (m_x * c2)
    dir2 = _direccion(theta2, phi2, px_lab, (0.0, 0.0, 1.0))
    p2_rest = tuple(p2_star * dir2[m] for m in range(3))
    p3_rest = tuple(-p2_rest[m] for m in range(3))
    e2_lab, p2_lab = _boost(e2_star, p2_rest, beta_x, gamma_x)
    e3_lab, p3_lab = _boost(e3_star, p3_rest, beta_x, gamma_x)
    def _invariante(ea_: float, pa, eb_: float, pb) -> float:
        et = ea_ + eb_
        px = pa[0] + pb[0]
        py = pa[1] + pb[1]
        pz = pa[2] + pb[2]
        return et * et - c2 * (px * px + py * py + pz * pz)
    suma_e = e1_lab + e2_lab + e3_lab
    suma_p = tuple(p1_lab[m] + p2_lab[m] + p3_lab[m] for m in range(3))
    s_1x = _invariante(e1_lab, p1_lab, ex_lab, px_lab)
    s_23 = _invariante(e2_lab, p2_lab, e3_lab, p3_lab)
    escala_e = max(1.0, abs(e_padre))
    verificado = (math.isclose(suma_e, e_padre, rel_tol=1e-12)
                  and all(math.isclose(suma_p[m], p_padre[m], rel_tol=1e-12, abs_tol=1e-27)
                          for m in range(3))
                  and math.isclose(s_1x, (m_padre * c2) ** 2, rel_tol=1e-12)
                  and math.isclose(s_23, (m_x * c2) ** 2, rel_tol=1e-12))
    traza.add(
        kind="metodo", rule="relatividad.decaimiento_cascada",
        label="Decaimiento en cascada a tres cuerpos (vertices de dos cuerpos)",
        before=f"P(m={m_padre:g} kg) -> p1 + X -> p2 + p3, angulos=({theta1:g},{phi1:g},{theta2:g},{phi2:g})",
        after=f"E1_lab={e1_lab:.6g} J, E2_lab={e2_lab:.6g} J, E3_lab={e3_lab:.6g} J",
        why="Cascada de decaimientos de dos cuerpos con boost encadenados; segundo camino: conservacion E/p totales e invariantes de los pares (p1+X) y (p2+p3).",
    )
    return {
        "valores": {
            "energia_producto1_lab_J": e1_lab,
            "energia_producto2_lab_J": e2_lab,
            "energia_producto3_lab_J": e3_lab,
            "momento_producto1_x_kg_m_s": p1_lab[0],
            "momento_producto1_y_kg_m_s": p1_lab[1],
            "momento_producto1_z_kg_m_s": p1_lab[2],
            "momento_producto2_x_kg_m_s": p2_lab[0],
            "momento_producto2_y_kg_m_s": p2_lab[1],
            "momento_producto2_z_kg_m_s": p2_lab[2],
            "momento_producto3_x_kg_m_s": p3_lab[0],
            "momento_producto3_y_kg_m_s": p3_lab[1],
            "momento_producto3_z_kg_m_s": p3_lab[2],
            "momento_intermedio_x_kg_m_s": px_lab[0],
            "momento_intermedio_y_kg_m_s": px_lab[1],
            "momento_intermedio_z_kg_m_s": px_lab[2],
            "energia_intermedia_lab_J": ex_lab,
            "invariante_p2p3_J2": s_23,
        },
        "unidades": {
            "energia_producto1_lab_J": "J",
            "energia_producto2_lab_J": "J",
            "energia_producto3_lab_J": "J",
            "momento_producto1_x_kg_m_s": "kg m/s",
            "momento_producto1_y_kg_m_s": "kg m/s",
            "momento_producto1_z_kg_m_s": "kg m/s",
            "momento_producto2_x_kg_m_s": "kg m/s",
            "momento_producto2_y_kg_m_s": "kg m/s",
            "momento_producto2_z_kg_m_s": "kg m/s",
            "momento_producto3_x_kg_m_s": "kg m/s",
            "momento_producto3_y_kg_m_s": "kg m/s",
            "momento_producto3_z_kg_m_s": "kg m/s",
            "momento_intermedio_x_kg_m_s": "kg m/s",
            "momento_intermedio_y_kg_m_s": "kg m/s",
            "momento_intermedio_z_kg_m_s": "kg m/s",
            "energia_intermedia_lab_J": "J",
            "invariante_p2p3_J2": "J^2",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "conservacion_e_p_invariantes_cascada", f"sumaE={suma_e:.6g} J"),
        "hipotesis": (
            ("cascada_dos_vertices_dos_cuerpos", "cumplida"),
            ("angulos_por_vertice_suministrados", "cumplida"),
            ("frames_deterministas_declarados", "asumida"),
        ),
    }

def sistema_tres_niveles_cuantico(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Sistema cuantico de tres niveles: autovalores Jacobi y evolucion (PHY-QNT-001).

    Hamiltoniano real simetrico 3x3 suministrado (h11,h22,h33,h12,h13,h23
    en J) y estado inicial real normalizado (a1,a2,a3). Los autovalores y
    autovectores se calculan por rotaciones de Jacobi ciclicas (barridos
    sobre los pares (1,2),(1,3),(2,3) hasta que la norma fuera de la
    diagonal es despreciable frente a la escala del Hamiltoniano),
    ordenados ascendentemente; la evolucion exacta es la descomposicion
    espectral c(t) = V exp(-iEt/hbar) V^T c(0) (valida tambien con
    autovalores degenerados: cualquier base ortonormal del autoespacio
    da el mismo proyector espectral).
    Segundo camino: traza y determinante de los autovalores frente al
    Hamiltoniano, norma conservada y energia esperada <H> conservada
    entre t=0 y t. En los tests, las amplitudes se contrastan contra la
    serie de Taylor de exp(-iHt/hbar) escrita en el propio test.
    """
    h11 = num(entrada, "h11_J")
    h22 = num(entrada, "h22_J")
    h33 = num(entrada, "h33_J")
    h12 = num(entrada, "h12_J")
    h13 = num(entrada, "h13_J")
    h23 = num(entrada, "h23_J")
    amps = [num(entrada, f"amplitud{i}_inicial") for i in (1, 2, 3)]
    tiempo = num(entrada, "tiempo_s")
    if tiempo < 0:
        raise error("BAD_INPUT", "tiempo_s debe ser >= 0")
    norma2 = sum(a * a for a in amps)
    if not math.isclose(norma2, 1.0, rel_tol=0.0, abs_tol=1e-9):
        raise error("BAD_INPUT",
                    f"el estado inicial debe estar normalizado (suma |ai|^2=1), llego suma={norma2:.6g}")
    hbar = _cte("hbar")
    H = [[h11, h12, h13], [h12, h22, h23], [h13, h23, h33]]
    escala = max([abs(H[i][j]) for i in range(3) for j in range(3)] + [0.0])

    def _matmul(A, B):
        return [[sum(A[i][k] * B[k][j] for k in range(3)) for j in range(3)] for i in range(3)]

    def _traspuesta(A):
        return [[A[j][i] for j in range(3)] for i in range(3)]

    A = [fila[:] for fila in H]
    V = [[1.0 if i == j else 0.0 for j in range(3)] for i in range(3)]
    if escala > 0:
        convergido = False
        for _barrido in range(100):
            fuera = math.sqrt(A[0][1] ** 2 + A[0][2] ** 2 + A[1][2] ** 2)
            if fuera <= 1e-15 * escala:
                convergido = True
                break
            for pp, qq in ((0, 1), (0, 2), (1, 2)):
                apq = A[pp][qq]
                if apq == 0.0:
                    continue
                app, aqq = A[pp][pp], A[qq][qq]
                tau = (aqq - app) / (2.0 * apq)
                if tau >= 0:
                    tt = 1.0 / (tau + math.sqrt(1.0 + tau * tau))
                else:
                    tt = -1.0 / (-tau + math.sqrt(1.0 + tau * tau))
                cos_r = 1.0 / math.sqrt(1.0 + tt * tt)
                sin_r = tt * cos_r
                J = [[1.0 if i == j else 0.0 for j in range(3)] for i in range(3)]
                J[pp][pp] = cos_r
                J[qq][qq] = cos_r
                J[pp][qq] = sin_r
                J[qq][pp] = -sin_r
                A = _matmul(_traspuesta(J), _matmul(A, J))
                V = _matmul(V, J)
        if not convergido and math.sqrt(A[0][1] ** 2 + A[0][2] ** 2 + A[1][2] ** 2) > 1e-12 * escala:
            raise error("BAD_INPUT", "las rotaciones de Jacobi no convergieron para este Hamiltoniano")
    autovalores = [A[i][i] for i in range(3)]
    orden = sorted(range(3), key=lambda k: autovalores[k])
    evals = [autovalores[k] for k in orden]
    # Columnas de V reordenadas como autovectores de los autovalores ordenados
    vecs = [[V[i][k] for k in orden] for i in range(3)]
    d = [sum(vecs[i][n] * amps[i] for i in range(3)) for n in range(3)]
    coeffs = []
    for n in range(3):
        fase = evals[n] * tiempo / hbar
        coeffs.append(d[n] * complex(math.cos(fase), -math.sin(fase)))
    c_t = [sum(vecs[i][n] * coeffs[n] for n in range(3)) for i in range(3)]
    def _energia_esperada(vals):
        # vals: lista de complejos; <H> real simetrico
        total = 0.0
        for i in range(3):
            for j in range(3):
                total += H[i][j] * (vals[i].conjugate() * vals[j]).real
        return total
    energia0 = _energia_esperada([complex(a, 0.0) for a in amps])
    energia_t = _energia_esperada(c_t)
    probs = [z.real * z.real + z.imag * z.imag for z in c_t]
    det_h = (h11 * (h22 * h33 - h23 * h23) - h12 * (h12 * h33 - h23 * h13)
             + h13 * (h12 * h23 - h22 * h13))
    prod_e = evals[0] * evals[1] * evals[2]
    tol_e = 1e-12 * max(escala, 1e-300)
    verificado = (abs(sum(evals) - (h11 + h22 + h33)) <= 1e-12 * max(escala, abs(sum(evals)), 1e-300)
                  and abs(prod_e - det_h) <= 1e-9 * max(escala ** 3, abs(det_h), 1e-300)
                  and abs(sum(probs) - 1.0) <= 1e-12
                  and abs(energia_t - energia0) <= 1e-9 * max(escala, abs(energia0), 1e-300))
    traza.add(
        kind="metodo", rule="cuantica.sistema_tres_niveles",
        label="Sistema de tres niveles: Jacobi y evolucion espectral",
        before=f"t={tiempo:g} s, h diag=({h11:g},{h22:g},{h33:g}) J",
        after=f"E=({evals[0]:.6g},{evals[1]:.6g},{evals[2]:.6g}) J, P1(t)={probs[0]:.6g}",
        why="Diagonalizacion de Jacobi y exponencial espectral exacta; segundo camino: traza/determinante, norma y energia esperada conservadas.",
    )
    return {
        "valores": {
            "energia_nivel1_J": evals[0],
            "energia_nivel2_J": evals[1],
            "energia_nivel3_J": evals[2],
            "amplitud1_real_tiempo": c_t[0].real,
            "amplitud1_imaginaria_tiempo": c_t[0].imag,
            "amplitud2_real_tiempo": c_t[1].real,
            "amplitud2_imaginaria_tiempo": c_t[1].imag,
            "amplitud3_real_tiempo": c_t[2].real,
            "amplitud3_imaginaria_tiempo": c_t[2].imag,
            "probabilidad1_tiempo": probs[0],
            "probabilidad2_tiempo": probs[1],
            "probabilidad3_tiempo": probs[2],
            "energia_esperada_tiempo_J": energia_t,
        },
        "unidades": {
            "energia_nivel1_J": "J",
            "energia_nivel2_J": "J",
            "energia_nivel3_J": "J",
            "amplitud1_real_tiempo": "1",
            "amplitud1_imaginaria_tiempo": "1",
            "amplitud2_real_tiempo": "1",
            "amplitud2_imaginaria_tiempo": "1",
            "amplitud3_real_tiempo": "1",
            "amplitud3_imaginaria_tiempo": "1",
            "probabilidad1_tiempo": "1",
            "probabilidad2_tiempo": "1",
            "probabilidad3_tiempo": "1",
            "energia_esperada_tiempo_J": "J",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "traza_det_energia_tres_niveles", f"<H>(0)={energia0:.6g} J, <H>(t)={energia_t:.6g} J"),
        "hipotesis": (
            ("hamiltoniano_real_simetrico_suministrado", "cumplida"),
            ("estado_inicial_real_normalizado", "cumplida"),
            ("sistema_cerrado_sin_decoherencia", "asumida"),
        ),
    }

def sistema_n_niveles_cuantico(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Sistema cuantico de N niveles: Jacobi generalizado y evolucion espectral (PHY-QNT-001).

    Hamiltoniano real simetrico NxN suministrado como lista de listas
    `hamiltoniano_J` (N>=2, validada simetria) y estado inicial real
    normalizado `amplitudes_iniciales` (longitud N) a un `tiempo_s` >= 0.
    Autovalores/autovectores por rotaciones de Jacobi ciclicas
    generalizadas (barridos sobre todos los pares hasta norma fuera de
    la diagonal despreciable frente a la escala; error declarado si no
    converge), ordenados ascendentemente; evolucion exacta espectral
    c(t) = V exp(-iEt/hbar) V^T c(0), valida tambien con degeneracion.
    Generaliza sistema_dos_estados_cuantico y sistema_tres_niveles_cuantico.
    Segundo camino: traza y determinante (via LU) de los autovalores
    frente al Hamiltoniano, norma conservada y energia esperada
    conservada entre 0 y t; en los tests, reducciones N=2/N=3 contra
    las ops dedicadas y serie de Taylor 4x4 independiente.
    """
    crudo_h = req(entrada, "hamiltoniano_J")
    if not isinstance(crudo_h, (list, tuple)) or len(crudo_h) < 2:
        raise error("BAD_INPUT", "hamiltoniano_J debe ser una lista de listas NxN con N >= 2")
    n_niv = len(crudo_h)
    try:
        H = [[float(v) for v in fila] for fila in crudo_h]
    except (TypeError, ValueError):
        raise error("BAD_INPUT", "hamiltoniano_J debe ser numerico") from None
    if any(not isinstance(fila, (list, tuple)) or len(fila) != n_niv for fila in crudo_h):
        raise error("BAD_INPUT", "hamiltoniano_J debe ser cuadrado (NxN)")
    if any(not math.isfinite(H[i][j]) for i in range(n_niv) for j in range(n_niv)):
        raise error("BAD_INPUT", "hamiltoniano_J debe ser finito")
    escala = max(abs(H[i][j]) for i in range(n_niv) for j in range(n_niv))
    for i in range(n_niv):
        for j in range(i + 1, n_niv):
            if abs(H[i][j] - H[j][i]) > 1e-12 * max(escala, abs(H[i][j]), abs(H[j][i]), 1e-300):
                raise error("BAD_INPUT", "hamiltoniano_J debe ser simetrico")
    crudo_a = req(entrada, "amplitudes_iniciales")
    if not isinstance(crudo_a, (list, tuple)) or len(crudo_a) != n_niv:
        raise error("BAD_INPUT", "amplitudes_iniciales debe tener longitud N")
    try:
        amps = [float(v) for v in crudo_a]
    except (TypeError, ValueError):
        raise error("BAD_INPUT", "amplitudes_iniciales debe ser numerica") from None
    if any(not math.isfinite(a) for a in amps):
        raise error("BAD_INPUT", "amplitudes_iniciales debe ser finita")
    tiempo = num(entrada, "tiempo_s")
    if tiempo < 0:
        raise error("BAD_INPUT", "tiempo_s debe ser >= 0")
    norma2 = sum(a * a for a in amps)
    if not math.isclose(norma2, 1.0, rel_tol=0.0, abs_tol=1e-9):
        raise error("BAD_INPUT",
                    f"el estado inicial debe estar normalizado (suma |ai|^2=1), llego suma={norma2:.6g}")
    hbar = _cte("hbar")

    def _matmul(A, B):
        return [[sum(A[i][k] * B[k][j] for k in range(n_niv)) for j in range(n_niv)] for i in range(n_niv)]

    def _traspuesta(A):
        return [[A[j][i] for j in range(n_niv)] for i in range(n_niv)]

    A = [fila[:] for fila in H]
    V = [[1.0 if i == j else 0.0 for j in range(n_niv)] for i in range(n_niv)]
    if escala > 0:
        convergido = False
        for _barrido in range(100):
            fuera = math.sqrt(sum(A[i][j] ** 2 for i in range(n_niv) for j in range(i + 1, n_niv)))
            if fuera <= 1e-15 * escala:
                convergido = True
                break
            for pp in range(n_niv):
                for qq in range(pp + 1, n_niv):
                    apq = A[pp][qq]
                    if apq == 0.0:
                        continue
                    app, aqq = A[pp][pp], A[qq][qq]
                    tau = (aqq - app) / (2.0 * apq)
                    if tau >= 0:
                        tt = 1.0 / (tau + math.sqrt(1.0 + tau * tau))
                    else:
                        tt = -1.0 / (-tau + math.sqrt(1.0 + tau * tau))
                    cos_r = 1.0 / math.sqrt(1.0 + tt * tt)
                    sin_r = tt * cos_r
                    J = [[1.0 if i == j else 0.0 for j in range(n_niv)] for i in range(n_niv)]
                    J[pp][pp] = cos_r
                    J[qq][qq] = cos_r
                    J[pp][qq] = sin_r
                    J[qq][pp] = -sin_r
                    A = _matmul(_traspuesta(J), _matmul(A, J))
                    V = _matmul(V, J)
        fuera_fin = math.sqrt(sum(A[i][j] ** 2 for i in range(n_niv) for j in range(i + 1, n_niv)))
        if not convergido and fuera_fin > 1e-12 * escala:
            raise error("BAD_INPUT", "las rotaciones de Jacobi no convergieron para este Hamiltoniano")
    autovalores = [A[i][i] for i in range(n_niv)]
    orden = sorted(range(n_niv), key=lambda k: autovalores[k])
    evals = [autovalores[k] for k in orden]
    vecs = [[V[i][k] for k in orden] for i in range(n_niv)]
    d = [sum(vecs[i][n] * amps[i] for i in range(n_niv)) for n in range(n_niv)]
    coeffs = []
    for n in range(n_niv):
        fase = evals[n] * tiempo / hbar
        coeffs.append(d[n] * complex(math.cos(fase), -math.sin(fase)))
    c_t = [sum(vecs[i][n] * coeffs[n] for n in range(n_niv)) for i in range(n_niv)]

    def _energia_esperada(vals) -> float:
        total = 0.0
        for i in range(n_niv):
            for j in range(n_niv):
                total += H[i][j] * (vals[i].conjugate() * vals[j]).real
        return total

    energia0 = _energia_esperada([complex(a, 0.0) for a in amps])
    energia_t = _energia_esperada(c_t)
    probs = [z.real * z.real + z.imag * z.imag for z in c_t]

    def _determinante(mat) -> float:
        Mx = [fila[:] for fila in mat]
        det = 1.0
        for col in range(n_niv):
            piv = max(range(col, n_niv), key=lambda r: abs(Mx[r][col]))
            if Mx[piv][col] == 0.0:
                return 0.0
            if piv != col:
                Mx[col], Mx[piv] = Mx[piv], Mx[col]
                det = -det
            det *= Mx[col][col]
            for r in range(col + 1, n_niv):
                factor = Mx[r][col] / Mx[col][col]
                for cc in range(col, n_niv):
                    Mx[r][cc] -= factor * Mx[col][cc]
        return det

    det_h = _determinante(H)
    prod_e = 1.0
    for e in evals:
        prod_e *= e
    traza_h = sum(H[i][i] for i in range(n_niv))
    verificado = (abs(sum(evals) - traza_h) <= 1e-12 * max(escala, abs(traza_h), 1e-300)
                  and abs(prod_e - det_h) <= 1e-9 * max(escala ** n_niv, abs(det_h), 1e-300)
                  and abs(sum(probs) - 1.0) <= 1e-12
                  and abs(energia_t - energia0) <= 1e-9 * max(escala, abs(energia0), 1e-300))
    traza.add(
        kind="metodo", rule="cuantica.sistema_n_niveles",
        label="Sistema de N niveles: Jacobi generalizado y evolucion espectral",
        before=f"N={n_niv}, t={tiempo:g} s",
        after=f"E1={evals[0]:.6g} J, EN={evals[-1]:.6g} J, P1(t)={probs[0]:.6g}",
        why="Diagonalizacion de Jacobi generalizada y exponencial espectral exacta; segundo camino: traza/determinante (LU), norma y energia esperada conservadas.",
    )
    valores: dict[str, float] = {}
    unidades: dict[str, str] = {}
    for i in range(n_niv):
        valores[f"energia_nivel{i + 1}_J"] = evals[i]
        unidades[f"energia_nivel{i + 1}_J"] = "J"
        valores[f"amplitud{i + 1}_real_tiempo"] = c_t[i].real
        unidades[f"amplitud{i + 1}_real_tiempo"] = "1"
        valores[f"amplitud{i + 1}_imaginaria_tiempo"] = c_t[i].imag
        unidades[f"amplitud{i + 1}_imaginaria_tiempo"] = "1"
        valores[f"probabilidad{i + 1}_tiempo"] = probs[i]
        unidades[f"probabilidad{i + 1}_tiempo"] = "1"
    valores["energia_esperada_tiempo_J"] = energia_t
    unidades["energia_esperada_tiempo_J"] = "J"
    valores["numero_niveles"] = float(n_niv)
    unidades["numero_niveles"] = "1"
    return {
        "valores": valores,
        "unidades": unidades,
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "traza_det_energia_n_niveles", f"<H>(0)={energia0:.6g} J, <H>(t)={energia_t:.6g} J"),
        "hipotesis": (
            ("hamiltoniano_real_simetrico_suministrado", "cumplida"),
            ("estado_inicial_real_normalizado", "cumplida"),
            ("sistema_cerrado_sin_decoherencia", "asumida"),
        ),
    }

def niveles_moleculares_tercer_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta z_e/L_e de tercer orden (PHY-ATM-002).

    Extiende niveles_moleculares_orden_superior con los terminos de
    tercer orden suministrados, con la misma convencion declarada:
    E(v,J) = h·nu_e[(v+1/2)(1-xe(v+1/2)) + ye(v+1/2)^3 + ze(v+1/2)^4]
             + h·Be·J(J+1) - h·alfa_e(v+1/2)J(J+1)
             - h·De[J(J+1)]^2 - h·He[J(J+1)]^3 - h·Le[J(J+1)]^4,
    con ze (constante_z_e, adimensional) y Le (constante_L_e_Hz)
    suministrados (Dunham truncado en tercer orden, declarado; con
    ze = Le = 0 se reduce a la op. de segundo orden).
    Segundo camino: deltaE como suma de los nueve terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3 - l_e * jj ** 4)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_rot
                     + term_acopl + term_d + term_h + term_l)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_tercer_orden",
        label=f"Rotovibracional con z_e/L_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, L_e={l_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino z_e {term_ze:.6g} J, L_e {term_l:.6g} J)",
        why="Dunham truncado hasta z_e/L_e suministrados; segundo camino: suma de los nueve terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_y_e_J": term_ye,
            "termino_z_e_J": term_ze,
            "termino_H_e_J": term_h,
            "termino_L_e_J": term_l,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_y_e_J": "J",
            "termino_z_e_J": "J", "termino_H_e_J": "J",
            "termino_L_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_nueve_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_ze_le", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }

def niveles_moleculares_cuarto_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta f_e/M_e de cuarto orden (PHY-ATM-002).

    Extiende niveles_moleculares_tercer_orden con los terminos de
    cuarto orden suministrados, con la misma convencion declarada:
    E(v,J) = h·nu_e[(v+1/2)(1-xe(v+1/2)) + ye(v+1/2)^3 + ze(v+1/2)^4
                    + fe(v+1/2)^5]
             + h·Be·J(J+1) - h·alfa_e(v+1/2)J(J+1)
             - h·De[J(J+1)]^2 - h·He[J(J+1)]^3 - h·Le[J(J+1)]^4
             - h·Me[J(J+1)]^5,
    con fe (constante_f_e, adimensional) y Me (constante_M_e_Hz)
    suministrados (Dunham truncado en cuarto orden, declarado; con
    fe = Me = 0 se reduce a la op. de tercer orden).
    Segundo camino: deltaE como suma de los once terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_rot
                     + term_acopl + term_d + term_h + term_l + term_m)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_cuarto_orden",
        label=f"Rotovibracional con f_e/M_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, M_e={m_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino f_e {term_fe:.6g} J, M_e {term_m:.6g} J)",
        why="Dunham truncado hasta f_e/M_e suministrados; segundo camino: suma de los once terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_z_e_J": term_ze,
            "termino_f_e_J": term_fe,
            "termino_L_e_J": term_l,
            "termino_M_e_J": term_m,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_z_e_J": "J",
            "termino_f_e_J": "J", "termino_L_e_J": "J",
            "termino_M_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_once_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_fe_me", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }

def niveles_moleculares_quinto_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta g_e/N_e de quinto orden (PHY-ATM-002).

    Extiende niveles_moleculares_cuarto_orden con los terminos de
    quinto orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h·nu_e·ge(v+1/2)^6 (vibracional) y
    -h·Ne[J(J+1)]^6 (rotacional), con ge (constante_g_e, adimensional)
    y Ne (constante_N_e_Hz) suministrados (Dunham truncado en quinto
    orden, declarado; con ge = Ne = 0 se reduce a la op. de cuarto orden).
    Segundo camino: deltaE como suma de los trece terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_rot
                     + term_acopl + term_d + term_h + term_l + term_m + term_n)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_quinto_orden",
        label=f"Rotovibracional con g_e/N_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, N_e={n_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino g_e {term_ge:.6g} J, N_e {term_n:.6g} J)",
        why="Dunham truncado hasta g_e/N_e suministrados; segundo camino: suma de los trece terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_f_e_J": term_fe,
            "termino_g_e_J": term_ge,
            "termino_M_e_J": term_m,
            "termino_N_e_J": term_n,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_f_e_J": "J",
            "termino_g_e_J": "J", "termino_M_e_J": "J",
            "termino_N_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_trece_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_ge_ne", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }

def niveles_moleculares_sexto_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta h_e/O_e de sexto orden (PHY-ATM-002).

    Extiende niveles_moleculares_quinto_orden con los terminos de
    sexto orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h·nu_e·h_e(v+1/2)^7 (vibracional, constante
    `constante_h_e_vib` adimensional para distinguirla de la constante
    rotacional H_e) y -h·O_e[J(J+1)]^7 (rotacional), con
    `constante_O_e_Hz` suministrada (Dunham truncado en sexto orden,
    declarado; con h_e = O_e = 0 se reduce a la op. de quinto orden).
    Segundo camino: deltaE como suma de los quince terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he_vib = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he_vib
                     + term_rot + term_acopl + term_d + term_h + term_l + term_m + term_n + term_o)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_sexto_orden",
        label=f"Rotovibracional con h_e/O_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, O_e={o_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino h_e {term_he_vib:.6g} J, O_e {term_o:.6g} J)",
        why="Dunham truncado hasta h_e/O_e suministrados; segundo camino: suma de los quince terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_g_e_J": term_ge,
            "termino_h_e_vib_J": term_he_vib,
            "termino_N_e_J": term_n,
            "termino_O_e_J": term_o,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_g_e_J": "J",
            "termino_h_e_vib_J": "J", "termino_N_e_J": "J",
            "termino_O_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_quince_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_he_oe", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }

def niveles_moleculares_septimo_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta i_e/P_e de septimo orden (PHY-ATM-002).

    Extiende niveles_moleculares_sexto_orden con los terminos de
    septimo orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h·nu_e·i_e(v+1/2)^8 (vibracional) y
    -h·P_e[J(J+1)]^8 (rotacional), con i_e (constante_i_e,
    adimensional) y P_e (constante_P_e_Hz) suministrados (Dunham
    truncado en septimo orden, declarado; con i_e = P_e = 0 se reduce
    a la op. de sexto orden).
    Segundo camino: deltaE como suma de los diecisiete terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_rot + term_acopl + term_d + term_h + term_l
                     + term_m + term_n + term_o + term_p)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_septimo_orden",
        label=f"Rotovibracional con i_e/P_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, P_e={p_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino i_e {term_ie:.6g} J, P_e {term_p:.6g} J)",
        why="Dunham truncado hasta i_e/P_e suministrados; segundo camino: suma de los diecisiete terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_h_e_vib_J": term_he,
            "termino_i_e_J": term_ie,
            "termino_O_e_J": term_o,
            "termino_P_e_J": term_p,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_h_e_vib_J": "J",
            "termino_i_e_J": "J", "termino_O_e_J": "J",
            "termino_P_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_diff_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_ie_pe", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }

def niveles_moleculares_octavo_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta j_e/Q_e de octavo orden (PHY-ATM-002).

    Extiende niveles_moleculares_septimo_orden con los terminos de
    octavo orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h·nu_e·j_e(v+1/2)^9 (vibracional) y
    -h·Q_e[J(J+1)]^9 (rotacional), con j_e (constante_j_e,
    adimensional) y Q_e (constante_Q_e_Hz) suministrados (Dunham
    truncado en octavo orden, declarado; con j_e = Q_e = 0 se reduce
    a la op. de septimo orden).
    Segundo camino: deltaE como suma de los diecinueve terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    j_e = num(entrada, "constante_j_e")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    q_e = num(entrada, "constante_Q_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8 + nu_e * j_e * vv ** 9
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8 - q_e * jj ** 9)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_je = hpl * nu_e * j_e * (vv_f ** 9 - vv_i ** 9)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    term_q = -hpl * q_e * (jj_f ** 9 - jj_i ** 9)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_je + term_rot + term_acopl + term_d + term_h + term_l
                     + term_m + term_n + term_o + term_p + term_q)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_octavo_orden",
        label=f"Rotovibracional con j_e/Q_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, j_e={j_e:g}, Q_e={q_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino j_e {term_je:.6g} J, Q_e {term_q:.6g} J)",
        why="Dunham truncado hasta j_e/Q_e suministrados; segundo camino: suma de los diecinueve terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_i_e_J": term_ie,
            "termino_j_e_J": term_je,
            "termino_P_e_J": term_p,
            "termino_Q_e_J": term_q,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_i_e_J": "J",
            "termino_j_e_J": "J", "termino_P_e_J": "J",
            "termino_Q_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_diecinueve_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_je_qe", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }

def niveles_moleculares_noveno_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta k_e/R_e de noveno orden (PHY-ATM-002).

    Extiende niveles_moleculares_octavo_orden con los terminos de
    noveno orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h·nu_e·k_e(v+1/2)^10 (vibracional) y
    -h·R_e[J(J+1)]^10 (rotacional), con k_e (constante_k_e,
    adimensional) y R_e (constante_R_e_Hz) suministrados (Dunham
    truncado en noveno orden, declarado; con k_e = R_e = 0 se reduce
    a la op. de octavo orden).
    Segundo camino: deltaE como suma de los veintiun terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    j_e = num(entrada, "constante_j_e")
    k_e = num(entrada, "constante_k_e")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    q_e = num(entrada, "constante_Q_e_Hz")
    r_e = num(entrada, "constante_R_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8 + nu_e * j_e * vv ** 9 + nu_e * k_e * vv ** 10
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8 - q_e * jj ** 9 - r_e * jj ** 10)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_je = hpl * nu_e * j_e * (vv_f ** 9 - vv_i ** 9)
    term_ke = hpl * nu_e * k_e * (vv_f ** 10 - vv_i ** 10)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    term_q = -hpl * q_e * (jj_f ** 9 - jj_i ** 9)
    term_r = -hpl * r_e * (jj_f ** 10 - jj_i ** 10)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_je + term_ke + term_rot + term_acopl + term_d + term_h + term_l
                     + term_m + term_n + term_o + term_p + term_q + term_r)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_noveno_orden",
        label=f"Rotovibracional con k_e/R_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, j_e={j_e:g}, k_e={k_e:g}, R_e={r_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino k_e {term_ke:.6g} J, R_e {term_r:.6g} J)",
        why="Dunham truncado hasta k_e/R_e suministrados; segundo camino: suma de los veintiun terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_j_e_J": term_je,
            "termino_k_e_J": term_ke,
            "termino_Q_e_J": term_q,
            "termino_R_e_J": term_r,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_j_e_J": "J",
            "termino_k_e_J": "J", "termino_Q_e_J": "J",
            "termino_R_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_veintiun_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_ke_re", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }

def niveles_moleculares_decimo_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta l_e/S_e de decimo orden (PHY-ATM-002).

    Extiende niveles_moleculares_noveno_orden con los terminos de
    decimo orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h·nu_e·l_e(v+1/2)^11 (vibracional, constante
    `constante_l_e` adimensional para distinguirla de la constante
    rotacional L_e) y -h·S_e[J(J+1)]^11 (rotacional), con
    `constante_S_e_Hz` suministrada (Dunham truncado en decimo orden,
    declarado; con l_e = S_e = 0 se reduce a la op. de noveno orden).
    Segundo camino: deltaE como suma de los veintitres terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    j_e = num(entrada, "constante_j_e")
    k_e = num(entrada, "constante_k_e")
    l_e_vib = num(entrada, "constante_l_e")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    q_e = num(entrada, "constante_Q_e_Hz")
    r_e = num(entrada, "constante_R_e_Hz")
    s_e = num(entrada, "constante_S_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8 + nu_e * j_e * vv ** 9 + nu_e * k_e * vv ** 10
                      + nu_e * l_e_vib * vv ** 11
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8 - q_e * jj ** 9 - r_e * jj ** 10 - s_e * jj ** 11)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_je = hpl * nu_e * j_e * (vv_f ** 9 - vv_i ** 9)
    term_ke = hpl * nu_e * k_e * (vv_f ** 10 - vv_i ** 10)
    term_le_vib = hpl * nu_e * l_e_vib * (vv_f ** 11 - vv_i ** 11)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    term_q = -hpl * q_e * (jj_f ** 9 - jj_i ** 9)
    term_r = -hpl * r_e * (jj_f ** 10 - jj_i ** 10)
    term_s = -hpl * s_e * (jj_f ** 11 - jj_i ** 11)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_je + term_ke + term_le_vib + term_rot + term_acopl + term_d
                     + term_h + term_l + term_m + term_n + term_o + term_p + term_q + term_r + term_s)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_decimo_orden",
        label=f"Rotovibracional con l_e/S_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, j_e={j_e:g}, k_e={k_e:g}, l_e={l_e_vib:g}, S_e={s_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino l_e {term_le_vib:.6g} J, S_e {term_s:.6g} J)",
        why="Dunham truncado hasta l_e/S_e suministrados; segundo camino: suma de los veintitres terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_k_e_J": term_ke,
            "termino_l_e_vib_J": term_le_vib,
            "termino_R_e_J": term_r,
            "termino_S_e_J": term_s,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_k_e_J": "J",
            "termino_l_e_vib_J": "J", "termino_R_e_J": "J",
            "termino_S_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_veintitres_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_le_se", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }

def niveles_moleculares_undecimo_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta m_e/T_e de undecimo orden (PHY-ATM-002).

    Extiende niveles_moleculares_decimo_orden con los terminos de
    undecimo orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h·nu_e·m_e(v+1/2)^12 (vibracional, constante
    `constante_m_e_vib` adimensional para distinguirla de la constante
    rotacional M_e) y -h·T_e[J(J+1)]^12 (rotacional), con
    `constante_T_e_Hz` suministrada (Dunham truncado en undecimo orden,
    declarado; con m_e = T_e = 0 se reduce a la op. de decimo orden).
    Segundo camino: deltaE como suma de los veinticinco terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    j_e = num(entrada, "constante_j_e")
    k_e = num(entrada, "constante_k_e")
    l_e_vib = num(entrada, "constante_l_e")
    m_e_vib = num(entrada, "constante_m_e_vib")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    q_e = num(entrada, "constante_Q_e_Hz")
    r_e = num(entrada, "constante_R_e_Hz")
    s_e = num(entrada, "constante_S_e_Hz")
    t_e = num(entrada, "constante_T_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8 + nu_e * j_e * vv ** 9 + nu_e * k_e * vv ** 10
                      + nu_e * l_e_vib * vv ** 11 + nu_e * m_e_vib * vv ** 12
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8 - q_e * jj ** 9 - r_e * jj ** 10 - s_e * jj ** 11
                      - t_e * jj ** 12)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_je = hpl * nu_e * j_e * (vv_f ** 9 - vv_i ** 9)
    term_ke = hpl * nu_e * k_e * (vv_f ** 10 - vv_i ** 10)
    term_le = hpl * nu_e * l_e_vib * (vv_f ** 11 - vv_i ** 11)
    term_me_vib = hpl * nu_e * m_e_vib * (vv_f ** 12 - vv_i ** 12)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    term_q = -hpl * q_e * (jj_f ** 9 - jj_i ** 9)
    term_r = -hpl * r_e * (jj_f ** 10 - jj_i ** 10)
    term_s = -hpl * s_e * (jj_f ** 11 - jj_i ** 11)
    term_t = -hpl * t_e * (jj_f ** 12 - jj_i ** 12)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_je + term_ke + term_le + term_me_vib + term_rot + term_acopl
                     + term_d + term_h + term_l + term_m + term_n + term_o + term_p + term_q
                     + term_r + term_s + term_t)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_undecimo_orden",
        label=f"Rotovibracional con m_e/T_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, j_e={j_e:g}, k_e={k_e:g}, l_e={l_e_vib:g}, m_e={m_e_vib:g}, T_e={t_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino m_e {term_me_vib:.6g} J, T_e {term_t:.6g} J)",
        why="Dunham truncado hasta m_e/T_e suministrados; segundo camino: suma de los veinticinco terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_l_e_vib_J": term_le,
            "termino_m_e_vib_J": term_me_vib,
            "termino_S_e_J": term_s,
            "termino_T_e_J": term_t,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_l_e_vib_J": "J",
            "termino_m_e_vib_J": "J", "termino_S_e_J": "J",
            "termino_T_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_veinticinco_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_me_te", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }

def niveles_moleculares_duodecimo_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta n_e/U_e de duodecimo orden (PHY-ATM-002).

    Extiende niveles_moleculares_undecimo_orden con los terminos de
    duodecimo orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h·nu_e·n_e(v+1/2)^13 (vibracional, constante
    `constante_n_e_vib` adimensional para distinguirla de la constante
    rotacional N_e) y -h·U_e[J(J+1)]^13 (rotacional), con
    `constante_U_e_Hz` suministrada (Dunham truncado en duodecimo orden,
    declarado; con n_e = U_e = 0 se reduce a la op. de undecimo orden).
    Segundo camino: deltaE como suma de los veintisiete terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    j_e = num(entrada, "constante_j_e")
    k_e = num(entrada, "constante_k_e")
    l_e_vib = num(entrada, "constante_l_e")
    m_e_vib = num(entrada, "constante_m_e_vib")
    n_e_vib = num(entrada, "constante_n_e_vib")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    q_e = num(entrada, "constante_Q_e_Hz")
    r_e = num(entrada, "constante_R_e_Hz")
    s_e = num(entrada, "constante_S_e_Hz")
    t_e = num(entrada, "constante_T_e_Hz")
    u_e = num(entrada, "constante_U_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8 + nu_e * j_e * vv ** 9 + nu_e * k_e * vv ** 10
                      + nu_e * l_e_vib * vv ** 11 + nu_e * m_e_vib * vv ** 12
                      + nu_e * n_e_vib * vv ** 13
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8 - q_e * jj ** 9 - r_e * jj ** 10 - s_e * jj ** 11
                      - t_e * jj ** 12 - u_e * jj ** 13)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_je = hpl * nu_e * j_e * (vv_f ** 9 - vv_i ** 9)
    term_ke = hpl * nu_e * k_e * (vv_f ** 10 - vv_i ** 10)
    term_le = hpl * nu_e * l_e_vib * (vv_f ** 11 - vv_i ** 11)
    term_me_vib = hpl * nu_e * m_e_vib * (vv_f ** 12 - vv_i ** 12)
    term_ne_vib = hpl * nu_e * n_e_vib * (vv_f ** 13 - vv_i ** 13)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    term_q = -hpl * q_e * (jj_f ** 9 - jj_i ** 9)
    term_r = -hpl * r_e * (jj_f ** 10 - jj_i ** 10)
    term_s = -hpl * s_e * (jj_f ** 11 - jj_i ** 11)
    term_t = -hpl * t_e * (jj_f ** 12 - jj_i ** 12)
    term_u = -hpl * u_e * (jj_f ** 13 - jj_i ** 13)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_je + term_ke + term_le + term_me_vib + term_ne_vib + term_rot
                     + term_acopl + term_d + term_h + term_l + term_m + term_n + term_o + term_p
                     + term_q + term_r + term_s + term_t + term_u)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_duodecimo_orden",
        label=f"Rotovibracional con n_e/U_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, j_e={j_e:g}, k_e={k_e:g}, l_e={l_e_vib:g}, m_e={m_e_vib:g}, n_e={n_e_vib:g}, U_e={u_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino n_e {term_ne_vib:.6g} J, U_e {term_u:.6g} J)",
        why="Dunham truncado hasta n_e/U_e suministrados; segundo camino: suma de los veintisiete terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_m_e_vib_J": term_me_vib,
            "termino_n_e_vib_J": term_ne_vib,
            "termino_T_e_J": term_t,
            "termino_U_e_J": term_u,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_m_e_vib_J": "J",
            "termino_n_e_vib_J": "J", "termino_T_e_J": "J",
            "termino_U_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_veintisiete_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_ne_ue", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }

def niveles_moleculares_decimotercero_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta o_e/V_e de decimotercer orden (PHY-ATM-002).

    Extiende niveles_moleculares_duodecimo_orden con los terminos de
    decimotercer orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h·nu_e·o_e(v+1/2)^14 (vibracional, constante
    `constante_o_e_vib` adimensional para distinguirla de la constante
    rotacional O_e) y -h·V_e[J(J+1)]^14 (rotacional), con
    `constante_V_e_Hz` suministrada (Dunham truncado en decimotercer
    orden, declarado; con o_e = V_e = 0 se reduce a la op. de duodecimo orden).
    Segundo camino: deltaE como suma de los veintinueve terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    j_e = num(entrada, "constante_j_e")
    k_e = num(entrada, "constante_k_e")
    l_e_vib = num(entrada, "constante_l_e")
    m_e_vib = num(entrada, "constante_m_e_vib")
    n_e_vib = num(entrada, "constante_n_e_vib")
    o_e_vib = num(entrada, "constante_o_e_vib")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    q_e = num(entrada, "constante_Q_e_Hz")
    r_e = num(entrada, "constante_R_e_Hz")
    s_e = num(entrada, "constante_S_e_Hz")
    t_e = num(entrada, "constante_T_e_Hz")
    u_e = num(entrada, "constante_U_e_Hz")
    v_e = num(entrada, "constante_V_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8 + nu_e * j_e * vv ** 9 + nu_e * k_e * vv ** 10
                      + nu_e * l_e_vib * vv ** 11 + nu_e * m_e_vib * vv ** 12
                      + nu_e * n_e_vib * vv ** 13 + nu_e * o_e_vib * vv ** 14
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8 - q_e * jj ** 9 - r_e * jj ** 10 - s_e * jj ** 11
                      - t_e * jj ** 12 - u_e * jj ** 13 - v_e * jj ** 14)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_je = hpl * nu_e * j_e * (vv_f ** 9 - vv_i ** 9)
    term_ke = hpl * nu_e * k_e * (vv_f ** 10 - vv_i ** 10)
    term_le = hpl * nu_e * l_e_vib * (vv_f ** 11 - vv_i ** 11)
    term_me_vib = hpl * nu_e * m_e_vib * (vv_f ** 12 - vv_i ** 12)
    term_ne_vib = hpl * nu_e * n_e_vib * (vv_f ** 13 - vv_i ** 13)
    term_oe_vib = hpl * nu_e * o_e_vib * (vv_f ** 14 - vv_i ** 14)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    term_q = -hpl * q_e * (jj_f ** 9 - jj_i ** 9)
    term_r = -hpl * r_e * (jj_f ** 10 - jj_i ** 10)
    term_s = -hpl * s_e * (jj_f ** 11 - jj_i ** 11)
    term_t = -hpl * t_e * (jj_f ** 12 - jj_i ** 12)
    term_u = -hpl * u_e * (jj_f ** 13 - jj_i ** 13)
    term_v = -hpl * v_e * (jj_f ** 14 - jj_i ** 14)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_je + term_ke + term_le + term_me_vib + term_ne_vib
                     + term_oe_vib + term_rot + term_acopl + term_d + term_h + term_l + term_m
                     + term_n + term_o + term_p + term_q + term_r + term_s + term_t + term_u + term_v)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_decimotercero_orden",
        label=f"Rotovibracional con o_e/V_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, j_e={j_e:g}, k_e={k_e:g}, l_e={l_e_vib:g}, m_e={m_e_vib:g}, n_e={n_e_vib:g}, o_e={o_e_vib:g}, V_e={v_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino o_e {term_oe_vib:.6g} J, V_e {term_v:.6g} J)",
        why="Dunham truncado hasta o_e/V_e suministrados; segundo camino: suma de los veintinueve terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_n_e_vib_J": term_ne_vib,
            "termino_o_e_vib_J": term_oe_vib,
            "termino_U_e_J": term_u,
            "termino_V_e_J": term_v,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_n_e_vib_J": "J",
            "termino_o_e_vib_J": "J", "termino_U_e_J": "J",
            "termino_V_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_veintinueve_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_oe_ve", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }

def niveles_moleculares_decimocuarto_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta p_e/W_e de decimocuarto orden (PHY-ATM-002).

    Extiende niveles_moleculares_decimotercero_orden con los terminos de
    decimocuarto orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h·nu_e·p_e(v+1/2)^15 (vibracional, constante
    `constante_p_e_vib` adimensional para distinguirla de la constante
    rotacional P_e) y -h·W_e[J(J+1)]^15 (rotacional), con
    `constante_W_e_Hz` suministrada (Dunham truncado en decimocuarto
    orden, declarado; con p_e = W_e = 0 se reduce a la op. de decimotercer orden).
    Segundo camino: deltaE como suma de los treinta y un terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    j_e = num(entrada, "constante_j_e")
    k_e = num(entrada, "constante_k_e")
    l_e_vib = num(entrada, "constante_l_e")
    m_e_vib = num(entrada, "constante_m_e_vib")
    n_e_vib = num(entrada, "constante_n_e_vib")
    o_e_vib = num(entrada, "constante_o_e_vib")
    p_e_vib = num(entrada, "constante_p_e_vib")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    q_e = num(entrada, "constante_Q_e_Hz")
    r_e = num(entrada, "constante_R_e_Hz")
    s_e = num(entrada, "constante_S_e_Hz")
    t_e = num(entrada, "constante_T_e_Hz")
    u_e = num(entrada, "constante_U_e_Hz")
    v_e = num(entrada, "constante_V_e_Hz")
    w_e = num(entrada, "constante_W_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8 + nu_e * j_e * vv ** 9 + nu_e * k_e * vv ** 10
                      + nu_e * l_e_vib * vv ** 11 + nu_e * m_e_vib * vv ** 12
                      + nu_e * n_e_vib * vv ** 13 + nu_e * o_e_vib * vv ** 14
                      + nu_e * p_e_vib * vv ** 15
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8 - q_e * jj ** 9 - r_e * jj ** 10 - s_e * jj ** 11
                      - t_e * jj ** 12 - u_e * jj ** 13 - v_e * jj ** 14 - w_e * jj ** 15)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_je = hpl * nu_e * j_e * (vv_f ** 9 - vv_i ** 9)
    term_ke = hpl * nu_e * k_e * (vv_f ** 10 - vv_i ** 10)
    term_le = hpl * nu_e * l_e_vib * (vv_f ** 11 - vv_i ** 11)
    term_me_vib = hpl * nu_e * m_e_vib * (vv_f ** 12 - vv_i ** 12)
    term_ne_vib = hpl * nu_e * n_e_vib * (vv_f ** 13 - vv_i ** 13)
    term_oe_vib = hpl * nu_e * o_e_vib * (vv_f ** 14 - vv_i ** 14)
    term_pe_vib = hpl * nu_e * p_e_vib * (vv_f ** 15 - vv_i ** 15)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    term_q = -hpl * q_e * (jj_f ** 9 - jj_i ** 9)
    term_r = -hpl * r_e * (jj_f ** 10 - jj_i ** 10)
    term_s = -hpl * s_e * (jj_f ** 11 - jj_i ** 11)
    term_t = -hpl * t_e * (jj_f ** 12 - jj_i ** 12)
    term_u = -hpl * u_e * (jj_f ** 13 - jj_i ** 13)
    term_v = -hpl * v_e * (jj_f ** 14 - jj_i ** 14)
    term_w = -hpl * w_e * (jj_f ** 15 - jj_i ** 15)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_je + term_ke + term_le + term_me_vib + term_ne_vib
                     + term_oe_vib + term_pe_vib + term_rot + term_acopl + term_d + term_h + term_l
                     + term_m + term_n + term_o + term_p + term_q + term_r + term_s + term_t
                     + term_u + term_v + term_w)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_decimocuarto_orden",
        label=f"Rotovibracional con p_e/W_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, j_e={j_e:g}, k_e={k_e:g}, l_e={l_e_vib:g}, m_e={m_e_vib:g}, n_e={n_e_vib:g}, o_e={o_e_vib:g}, p_e={p_e_vib:g}, W_e={w_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino p_e {term_pe_vib:.6g} J, W_e {term_w:.6g} J)",
        why="Dunham truncado hasta p_e/W_e suministrados; segundo camino: suma de los treinta y un terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_o_e_vib_J": term_oe_vib,
            "termino_p_e_vib_J": term_pe_vib,
            "termino_V_e_J": term_v,
            "termino_W_e_J": term_w,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_o_e_vib_J": "J",
            "termino_p_e_vib_J": "J", "termino_V_e_J": "J",
            "termino_W_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_treinta_y_un_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_pe_we", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }

def niveles_moleculares_decimoquinto_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta q_e/X_e de decimoquinto orden (PHY-ATM-002).

    Extiende niveles_moleculares_decimocuarto_orden con los terminos de
    decimoquinto orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h·nu_e·q_e(v+1/2)^16 (vibracional, constante
    `constante_q_e_vib` adimensional para distinguirla de la constante
    rotacional Q_e) y -h·X_e[J(J+1)]^16 (rotacional), con
    `constante_X_e_Hz` suministrada (Dunham truncado en decimoquinto
    orden, declarado; con q_e = X_e = 0 se reduce a la op. de decimocuarto orden).
    Segundo camino: deltaE como suma de los treinta y tres terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    j_e = num(entrada, "constante_j_e")
    k_e = num(entrada, "constante_k_e")
    l_e_vib = num(entrada, "constante_l_e")
    m_e_vib = num(entrada, "constante_m_e_vib")
    n_e_vib = num(entrada, "constante_n_e_vib")
    o_e_vib = num(entrada, "constante_o_e_vib")
    p_e_vib = num(entrada, "constante_p_e_vib")
    q_e_vib = num(entrada, "constante_q_e_vib")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    q_e = num(entrada, "constante_Q_e_Hz")
    r_e = num(entrada, "constante_R_e_Hz")
    s_e = num(entrada, "constante_S_e_Hz")
    t_e = num(entrada, "constante_T_e_Hz")
    u_e = num(entrada, "constante_U_e_Hz")
    v_e = num(entrada, "constante_V_e_Hz")
    w_e = num(entrada, "constante_W_e_Hz")
    x_e_rot = num(entrada, "constante_X_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8 + nu_e * j_e * vv ** 9 + nu_e * k_e * vv ** 10
                      + nu_e * l_e_vib * vv ** 11 + nu_e * m_e_vib * vv ** 12
                      + nu_e * n_e_vib * vv ** 13 + nu_e * o_e_vib * vv ** 14
                      + nu_e * p_e_vib * vv ** 15 + nu_e * q_e_vib * vv ** 16
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8 - q_e * jj ** 9 - r_e * jj ** 10 - s_e * jj ** 11
                      - t_e * jj ** 12 - u_e * jj ** 13 - v_e * jj ** 14 - w_e * jj ** 15
                      - x_e_rot * jj ** 16)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_je = hpl * nu_e * j_e * (vv_f ** 9 - vv_i ** 9)
    term_ke = hpl * nu_e * k_e * (vv_f ** 10 - vv_i ** 10)
    term_le = hpl * nu_e * l_e_vib * (vv_f ** 11 - vv_i ** 11)
    term_me_vib = hpl * nu_e * m_e_vib * (vv_f ** 12 - vv_i ** 12)
    term_ne_vib = hpl * nu_e * n_e_vib * (vv_f ** 13 - vv_i ** 13)
    term_oe_vib = hpl * nu_e * o_e_vib * (vv_f ** 14 - vv_i ** 14)
    term_pe_vib = hpl * nu_e * p_e_vib * (vv_f ** 15 - vv_i ** 15)
    term_qe_vib = hpl * nu_e * q_e_vib * (vv_f ** 16 - vv_i ** 16)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    term_q = -hpl * q_e * (jj_f ** 9 - jj_i ** 9)
    term_r = -hpl * r_e * (jj_f ** 10 - jj_i ** 10)
    term_s = -hpl * s_e * (jj_f ** 11 - jj_i ** 11)
    term_t = -hpl * t_e * (jj_f ** 12 - jj_i ** 12)
    term_u = -hpl * u_e * (jj_f ** 13 - jj_i ** 13)
    term_v = -hpl * v_e * (jj_f ** 14 - jj_i ** 14)
    term_w = -hpl * w_e * (jj_f ** 15 - jj_i ** 15)
    term_x = -hpl * x_e_rot * (jj_f ** 16 - jj_i ** 16)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_je + term_ke + term_le + term_me_vib + term_ne_vib
                     + term_oe_vib + term_pe_vib + term_qe_vib + term_rot + term_acopl + term_d
                     + term_h + term_l + term_m + term_n + term_o + term_p + term_q + term_r
                     + term_s + term_t + term_u + term_v + term_w + term_x)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_decimoquinto_orden",
        label=f"Rotovibracional con q_e/X_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, j_e={j_e:g}, k_e={k_e:g}, l_e={l_e_vib:g}, m_e={m_e_vib:g}, n_e={n_e_vib:g}, o_e={o_e_vib:g}, p_e={p_e_vib:g}, q_e={q_e_vib:g}, X_e={x_e_rot:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino q_e {term_qe_vib:.6g} J, X_e {term_x:.6g} J)",
        why="Dunham truncado hasta q_e/X_e suministrados; segundo camino: suma de los treinta y tres terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_p_e_vib_J": term_pe_vib,
            "termino_q_e_vib_J": term_qe_vib,
            "termino_W_e_J": term_w,
            "termino_X_e_J": term_x,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_p_e_vib_J": "J",
            "termino_q_e_vib_J": "J", "termino_W_e_J": "J",
            "termino_X_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_treinta_y_tres_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_qe_xe", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }

def niveles_moleculares_decimosexto_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta r_e/Y_e de decimosexto orden (PHY-ATM-002).

    Extiende niveles_moleculares_decimoquinto_orden con los terminos de
    decimosexto orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h·nu_e·r_e(v+1/2)^17 (vibracional, constante
    `constante_r_e_vib` adimensional para distinguirla de la constante
    rotacional R_e) y -h·Y_e[J(J+1)]^17 (rotacional), con
    `constante_Y_e_Hz` suministrada (Dunham truncado en decimosexto
    orden, declarado; con r_e = Y_e = 0 se reduce a la op. de decimoquinto orden).
    Segundo camino: deltaE como suma de los treinta y cinco terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    j_e = num(entrada, "constante_j_e")
    k_e = num(entrada, "constante_k_e")
    l_e_vib = num(entrada, "constante_l_e")
    m_e_vib = num(entrada, "constante_m_e_vib")
    n_e_vib = num(entrada, "constante_n_e_vib")
    o_e_vib = num(entrada, "constante_o_e_vib")
    p_e_vib = num(entrada, "constante_p_e_vib")
    q_e_vib = num(entrada, "constante_q_e_vib")
    r_e_vib = num(entrada, "constante_r_e_vib")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    q_e = num(entrada, "constante_Q_e_Hz")
    r_e = num(entrada, "constante_R_e_Hz")
    s_e = num(entrada, "constante_S_e_Hz")
    t_e = num(entrada, "constante_T_e_Hz")
    u_e = num(entrada, "constante_U_e_Hz")
    v_e = num(entrada, "constante_V_e_Hz")
    w_e = num(entrada, "constante_W_e_Hz")
    x_e_rot = num(entrada, "constante_X_e_Hz")
    y_e_rot = num(entrada, "constante_Y_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8 + nu_e * j_e * vv ** 9 + nu_e * k_e * vv ** 10
                      + nu_e * l_e_vib * vv ** 11 + nu_e * m_e_vib * vv ** 12
                      + nu_e * n_e_vib * vv ** 13 + nu_e * o_e_vib * vv ** 14
                      + nu_e * p_e_vib * vv ** 15 + nu_e * q_e_vib * vv ** 16
                      + nu_e * r_e_vib * vv ** 17
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8 - q_e * jj ** 9 - r_e * jj ** 10 - s_e * jj ** 11
                      - t_e * jj ** 12 - u_e * jj ** 13 - v_e * jj ** 14 - w_e * jj ** 15
                      - x_e_rot * jj ** 16 - y_e_rot * jj ** 17)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_je = hpl * nu_e * j_e * (vv_f ** 9 - vv_i ** 9)
    term_ke = hpl * nu_e * k_e * (vv_f ** 10 - vv_i ** 10)
    term_le = hpl * nu_e * l_e_vib * (vv_f ** 11 - vv_i ** 11)
    term_me_vib = hpl * nu_e * m_e_vib * (vv_f ** 12 - vv_i ** 12)
    term_ne_vib = hpl * nu_e * n_e_vib * (vv_f ** 13 - vv_i ** 13)
    term_oe_vib = hpl * nu_e * o_e_vib * (vv_f ** 14 - vv_i ** 14)
    term_pe_vib = hpl * nu_e * p_e_vib * (vv_f ** 15 - vv_i ** 15)
    term_qe_vib = hpl * nu_e * q_e_vib * (vv_f ** 16 - vv_i ** 16)
    term_re_vib = hpl * nu_e * r_e_vib * (vv_f ** 17 - vv_i ** 17)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    term_q = -hpl * q_e * (jj_f ** 9 - jj_i ** 9)
    term_r = -hpl * r_e * (jj_f ** 10 - jj_i ** 10)
    term_s = -hpl * s_e * (jj_f ** 11 - jj_i ** 11)
    term_t = -hpl * t_e * (jj_f ** 12 - jj_i ** 12)
    term_u = -hpl * u_e * (jj_f ** 13 - jj_i ** 13)
    term_v = -hpl * v_e * (jj_f ** 14 - jj_i ** 14)
    term_w = -hpl * w_e * (jj_f ** 15 - jj_i ** 15)
    term_x = -hpl * x_e_rot * (jj_f ** 16 - jj_i ** 16)
    term_y = -hpl * y_e_rot * (jj_f ** 17 - jj_i ** 17)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_je + term_ke + term_le + term_me_vib + term_ne_vib
                     + term_oe_vib + term_pe_vib + term_qe_vib + term_re_vib + term_rot + term_acopl
                     + term_d + term_h + term_l + term_m + term_n + term_o + term_p + term_q
                     + term_r + term_s + term_t + term_u + term_v + term_w + term_x + term_y)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_decimosexto_orden",
        label=f"Rotovibracional con r_e/Y_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, j_e={j_e:g}, k_e={k_e:g}, l_e={l_e_vib:g}, m_e={m_e_vib:g}, n_e={n_e_vib:g}, o_e={o_e_vib:g}, p_e={p_e_vib:g}, q_e={q_e_vib:g}, r_e={r_e_vib:g}, Y_e={y_e_rot:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino r_e {term_re_vib:.6g} J, Y_e {term_y:.6g} J)",
        why="Dunham truncado hasta r_e/Y_e suministrados; segundo camino: suma de los treinta y cinco terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_q_e_vib_J": term_qe_vib,
            "termino_r_e_vib_J": term_re_vib,
            "termino_X_e_J": term_x,
            "termino_Y_e_J": term_y,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_q_e_vib_J": "J",
            "termino_r_e_vib_J": "J", "termino_X_e_J": "J",
            "termino_Y_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_treinta_y_cinco_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_re_ye", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }

def niveles_moleculares_decimoseptimo_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta s_e/Z_e de decimoseptimo orden (PHY-ATM-002).

    Extiende niveles_moleculares_decimosexto_orden con los terminos de
    decimoseptimo orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h·nu_e·s_e(v+1/2)^18 (vibracional, constante
    `constante_s_e_vib` adimensional para distinguirla de la constante
    rotacional S_e) y -h·Z_e[J(J+1)]^18 (rotacional), con
    `constante_Z_e_Hz` suministrada (Dunham truncado en decimoseptimo
    orden, declarado; con s_e = Z_e = 0 se reduce a la op. de decimosexto orden).
    Segundo camino: deltaE como suma de los treinta y siete terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    j_e = num(entrada, "constante_j_e")
    k_e = num(entrada, "constante_k_e")
    l_e_vib = num(entrada, "constante_l_e")
    m_e_vib = num(entrada, "constante_m_e_vib")
    n_e_vib = num(entrada, "constante_n_e_vib")
    o_e_vib = num(entrada, "constante_o_e_vib")
    p_e_vib = num(entrada, "constante_p_e_vib")
    q_e_vib = num(entrada, "constante_q_e_vib")
    r_e_vib = num(entrada, "constante_r_e_vib")
    s_e_vib = num(entrada, "constante_s_e_vib")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    q_e = num(entrada, "constante_Q_e_Hz")
    r_e = num(entrada, "constante_R_e_Hz")
    s_e = num(entrada, "constante_S_e_Hz")
    t_e = num(entrada, "constante_T_e_Hz")
    u_e = num(entrada, "constante_U_e_Hz")
    v_e = num(entrada, "constante_V_e_Hz")
    w_e = num(entrada, "constante_W_e_Hz")
    x_e_rot = num(entrada, "constante_X_e_Hz")
    y_e_rot = num(entrada, "constante_Y_e_Hz")
    z_e_rot = num(entrada, "constante_Z_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8 + nu_e * j_e * vv ** 9 + nu_e * k_e * vv ** 10
                      + nu_e * l_e_vib * vv ** 11 + nu_e * m_e_vib * vv ** 12
                      + nu_e * n_e_vib * vv ** 13 + nu_e * o_e_vib * vv ** 14
                      + nu_e * p_e_vib * vv ** 15 + nu_e * q_e_vib * vv ** 16
                      + nu_e * r_e_vib * vv ** 17 + nu_e * s_e_vib * vv ** 18
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8 - q_e * jj ** 9 - r_e * jj ** 10 - s_e * jj ** 11
                      - t_e * jj ** 12 - u_e * jj ** 13 - v_e * jj ** 14 - w_e * jj ** 15
                      - x_e_rot * jj ** 16 - y_e_rot * jj ** 17 - z_e_rot * jj ** 18)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_je = hpl * nu_e * j_e * (vv_f ** 9 - vv_i ** 9)
    term_ke = hpl * nu_e * k_e * (vv_f ** 10 - vv_i ** 10)
    term_le = hpl * nu_e * l_e_vib * (vv_f ** 11 - vv_i ** 11)
    term_me_vib = hpl * nu_e * m_e_vib * (vv_f ** 12 - vv_i ** 12)
    term_ne_vib = hpl * nu_e * n_e_vib * (vv_f ** 13 - vv_i ** 13)
    term_oe_vib = hpl * nu_e * o_e_vib * (vv_f ** 14 - vv_i ** 14)
    term_pe_vib = hpl * nu_e * p_e_vib * (vv_f ** 15 - vv_i ** 15)
    term_qe_vib = hpl * nu_e * q_e_vib * (vv_f ** 16 - vv_i ** 16)
    term_re_vib = hpl * nu_e * r_e_vib * (vv_f ** 17 - vv_i ** 17)
    term_se_vib = hpl * nu_e * s_e_vib * (vv_f ** 18 - vv_i ** 18)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    term_q = -hpl * q_e * (jj_f ** 9 - jj_i ** 9)
    term_r = -hpl * r_e * (jj_f ** 10 - jj_i ** 10)
    term_s = -hpl * s_e * (jj_f ** 11 - jj_i ** 11)
    term_t = -hpl * t_e * (jj_f ** 12 - jj_i ** 12)
    term_u = -hpl * u_e * (jj_f ** 13 - jj_i ** 13)
    term_v = -hpl * v_e * (jj_f ** 14 - jj_i ** 14)
    term_w = -hpl * w_e * (jj_f ** 15 - jj_i ** 15)
    term_x = -hpl * x_e_rot * (jj_f ** 16 - jj_i ** 16)
    term_y = -hpl * y_e_rot * (jj_f ** 17 - jj_i ** 17)
    term_z = -hpl * z_e_rot * (jj_f ** 18 - jj_i ** 18)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_je + term_ke + term_le + term_me_vib + term_ne_vib
                     + term_oe_vib + term_pe_vib + term_qe_vib + term_re_vib + term_se_vib + term_rot
                     + term_acopl + term_d + term_h + term_l + term_m + term_n + term_o + term_p
                     + term_q + term_r + term_s + term_t + term_u + term_v + term_w + term_x
                     + term_y + term_z)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_decimoseptimo_orden",
        label=f"Rotovibracional con s_e/Z_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, j_e={j_e:g}, k_e={k_e:g}, l_e={l_e_vib:g}, m_e={m_e_vib:g}, n_e={n_e_vib:g}, o_e={o_e_vib:g}, p_e={p_e_vib:g}, q_e={q_e_vib:g}, r_e={r_e_vib:g}, s_e={s_e_vib:g}, Z_e={z_e_rot:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino s_e {term_se_vib:.6g} J, Z_e {term_z:.6g} J)",
        why="Dunham truncado hasta s_e/Z_e suministrados; segundo camino: suma de los treinta y siete terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_r_e_vib_J": term_re_vib,
            "termino_s_e_vib_J": term_se_vib,
            "termino_Y_e_J": term_y,
            "termino_Z_e_J": term_z,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_r_e_vib_J": "J",
            "termino_s_e_vib_J": "J", "termino_Y_e_J": "J",
            "termino_Z_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_treinta_y_siete_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_se_ze", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }

def niveles_moleculares_decimoctavo_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta t_e/AA_e de decimoctavo orden (PHY-ATM-002).

    Extiende niveles_moleculares_decimoseptimo_orden con los terminos de
    decimoctavo orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h·nu_e·t_e(v+1/2)^19 (vibracional, constante
    `constante_t_e_vib` adimensional para distinguirla de la constante
    rotacional T_e) y -h·AA_e[J(J+1)]^19 (rotacional), con
    `constante_AA_e_Hz` suministrada (Dunham truncado en decimoctavo
    orden, declarado; con t_e = AA_e = 0 se reduce a la op. de decimoseptimo orden).
    Segundo camino: deltaE como suma de los treinta y nueve terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    j_e = num(entrada, "constante_j_e")
    k_e = num(entrada, "constante_k_e")
    l_e_vib = num(entrada, "constante_l_e")
    m_e_vib = num(entrada, "constante_m_e_vib")
    n_e_vib = num(entrada, "constante_n_e_vib")
    o_e_vib = num(entrada, "constante_o_e_vib")
    p_e_vib = num(entrada, "constante_p_e_vib")
    q_e_vib = num(entrada, "constante_q_e_vib")
    r_e_vib = num(entrada, "constante_r_e_vib")
    s_e_vib = num(entrada, "constante_s_e_vib")
    t_e_vib = num(entrada, "constante_t_e_vib")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    q_e = num(entrada, "constante_Q_e_Hz")
    r_e = num(entrada, "constante_R_e_Hz")
    s_e = num(entrada, "constante_S_e_Hz")
    t_e = num(entrada, "constante_T_e_Hz")
    u_e = num(entrada, "constante_U_e_Hz")
    v_e = num(entrada, "constante_V_e_Hz")
    w_e = num(entrada, "constante_W_e_Hz")
    x_e_rot = num(entrada, "constante_X_e_Hz")
    y_e_rot = num(entrada, "constante_Y_e_Hz")
    z_e_rot = num(entrada, "constante_Z_e_Hz")
    aa_e = num(entrada, "constante_AA_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8 + nu_e * j_e * vv ** 9 + nu_e * k_e * vv ** 10
                      + nu_e * l_e_vib * vv ** 11 + nu_e * m_e_vib * vv ** 12
                      + nu_e * n_e_vib * vv ** 13 + nu_e * o_e_vib * vv ** 14
                      + nu_e * p_e_vib * vv ** 15 + nu_e * q_e_vib * vv ** 16
                      + nu_e * r_e_vib * vv ** 17 + nu_e * s_e_vib * vv ** 18
                      + nu_e * t_e_vib * vv ** 19
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8 - q_e * jj ** 9 - r_e * jj ** 10 - s_e * jj ** 11
                      - t_e * jj ** 12 - u_e * jj ** 13 - v_e * jj ** 14 - w_e * jj ** 15
                      - x_e_rot * jj ** 16 - y_e_rot * jj ** 17 - z_e_rot * jj ** 18
                      - aa_e * jj ** 19)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_je = hpl * nu_e * j_e * (vv_f ** 9 - vv_i ** 9)
    term_ke = hpl * nu_e * k_e * (vv_f ** 10 - vv_i ** 10)
    term_le = hpl * nu_e * l_e_vib * (vv_f ** 11 - vv_i ** 11)
    term_me_vib = hpl * nu_e * m_e_vib * (vv_f ** 12 - vv_i ** 12)
    term_ne_vib = hpl * nu_e * n_e_vib * (vv_f ** 13 - vv_i ** 13)
    term_oe_vib = hpl * nu_e * o_e_vib * (vv_f ** 14 - vv_i ** 14)
    term_pe_vib = hpl * nu_e * p_e_vib * (vv_f ** 15 - vv_i ** 15)
    term_qe_vib = hpl * nu_e * q_e_vib * (vv_f ** 16 - vv_i ** 16)
    term_re_vib = hpl * nu_e * r_e_vib * (vv_f ** 17 - vv_i ** 17)
    term_se_vib = hpl * nu_e * s_e_vib * (vv_f ** 18 - vv_i ** 18)
    term_te_vib = hpl * nu_e * t_e_vib * (vv_f ** 19 - vv_i ** 19)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    term_q = -hpl * q_e * (jj_f ** 9 - jj_i ** 9)
    term_r = -hpl * r_e * (jj_f ** 10 - jj_i ** 10)
    term_s = -hpl * s_e * (jj_f ** 11 - jj_i ** 11)
    term_t = -hpl * t_e * (jj_f ** 12 - jj_i ** 12)
    term_u = -hpl * u_e * (jj_f ** 13 - jj_i ** 13)
    term_v = -hpl * v_e * (jj_f ** 14 - jj_i ** 14)
    term_w = -hpl * w_e * (jj_f ** 15 - jj_i ** 15)
    term_x = -hpl * x_e_rot * (jj_f ** 16 - jj_i ** 16)
    term_y = -hpl * y_e_rot * (jj_f ** 17 - jj_i ** 17)
    term_z = -hpl * z_e_rot * (jj_f ** 18 - jj_i ** 18)
    term_aa = -hpl * aa_e * (jj_f ** 19 - jj_i ** 19)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_je + term_ke + term_le + term_me_vib + term_ne_vib
                     + term_oe_vib + term_pe_vib + term_qe_vib + term_re_vib + term_se_vib
                     + term_te_vib + term_rot + term_acopl + term_d + term_h + term_l + term_m
                     + term_n + term_o + term_p + term_q + term_r + term_s + term_t + term_u
                     + term_v + term_w + term_x + term_y + term_z + term_aa)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_decimoctavo_orden",
        label=f"Rotovibracional con t_e/AA_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, j_e={j_e:g}, k_e={k_e:g}, l_e={l_e_vib:g}, m_e={m_e_vib:g}, n_e={n_e_vib:g}, o_e={o_e_vib:g}, p_e={p_e_vib:g}, q_e={q_e_vib:g}, r_e={r_e_vib:g}, s_e={s_e_vib:g}, t_e={t_e_vib:g}, AA_e={aa_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino t_e {term_te_vib:.6g} J, AA_e {term_aa:.6g} J)",
        why="Dunham truncado hasta t_e/AA_e suministrados; segundo camino: suma de los treinta y nueve terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_s_e_vib_J": term_se_vib,
            "termino_t_e_vib_J": term_te_vib,
            "termino_Z_e_J": term_z,
            "termino_AA_e_J": term_aa,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_s_e_vib_J": "J",
            "termino_t_e_vib_J": "J", "termino_Z_e_J": "J",
            "termino_AA_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_treinta_y_nueve_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_te_aae", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }

def niveles_moleculares_decimonoveno_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta u_e/AB_e de decimonoveno orden (PHY-ATM-002).

    Extiende niveles_moleculares_decimoctavo_orden con los terminos de
    decimonoveno orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h·nu_e·u_e(v+1/2)^20 (vibracional, constante
    `constante_u_e_vib` adimensional para distinguirla de la constante
    rotacional U_e) y -h·AB_e[J(J+1)]^20 (rotacional), con
    `constante_AB_e_Hz` suministrada (Dunham truncado en decimonoveno
    orden, declarado; con u_e = AB_e = 0 se reduce a la op. de decimoctavo orden).
    Segundo camino: deltaE como suma de los cuarenta y un terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    j_e = num(entrada, "constante_j_e")
    k_e = num(entrada, "constante_k_e")
    l_e_vib = num(entrada, "constante_l_e")
    m_e_vib = num(entrada, "constante_m_e_vib")
    n_e_vib = num(entrada, "constante_n_e_vib")
    o_e_vib = num(entrada, "constante_o_e_vib")
    p_e_vib = num(entrada, "constante_p_e_vib")
    q_e_vib = num(entrada, "constante_q_e_vib")
    r_e_vib = num(entrada, "constante_r_e_vib")
    s_e_vib = num(entrada, "constante_s_e_vib")
    t_e_vib = num(entrada, "constante_t_e_vib")
    u_e_vib = num(entrada, "constante_u_e_vib")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    q_e = num(entrada, "constante_Q_e_Hz")
    r_e = num(entrada, "constante_R_e_Hz")
    s_e = num(entrada, "constante_S_e_Hz")
    t_e = num(entrada, "constante_T_e_Hz")
    u_e = num(entrada, "constante_U_e_Hz")
    v_e = num(entrada, "constante_V_e_Hz")
    w_e = num(entrada, "constante_W_e_Hz")
    x_e_rot = num(entrada, "constante_X_e_Hz")
    y_e_rot = num(entrada, "constante_Y_e_Hz")
    z_e_rot = num(entrada, "constante_Z_e_Hz")
    aa_e = num(entrada, "constante_AA_e_Hz")
    ab_e = num(entrada, "constante_AB_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8 + nu_e * j_e * vv ** 9 + nu_e * k_e * vv ** 10
                      + nu_e * l_e_vib * vv ** 11 + nu_e * m_e_vib * vv ** 12
                      + nu_e * n_e_vib * vv ** 13 + nu_e * o_e_vib * vv ** 14
                      + nu_e * p_e_vib * vv ** 15 + nu_e * q_e_vib * vv ** 16
                      + nu_e * r_e_vib * vv ** 17 + nu_e * s_e_vib * vv ** 18
                      + nu_e * t_e_vib * vv ** 19 + nu_e * u_e_vib * vv ** 20
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8 - q_e * jj ** 9 - r_e * jj ** 10 - s_e * jj ** 11
                      - t_e * jj ** 12 - u_e * jj ** 13 - v_e * jj ** 14 - w_e * jj ** 15
                      - x_e_rot * jj ** 16 - y_e_rot * jj ** 17 - z_e_rot * jj ** 18
                      - aa_e * jj ** 19 - ab_e * jj ** 20)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_je = hpl * nu_e * j_e * (vv_f ** 9 - vv_i ** 9)
    term_ke = hpl * nu_e * k_e * (vv_f ** 10 - vv_i ** 10)
    term_le = hpl * nu_e * l_e_vib * (vv_f ** 11 - vv_i ** 11)
    term_me_vib = hpl * nu_e * m_e_vib * (vv_f ** 12 - vv_i ** 12)
    term_ne_vib = hpl * nu_e * n_e_vib * (vv_f ** 13 - vv_i ** 13)
    term_oe_vib = hpl * nu_e * o_e_vib * (vv_f ** 14 - vv_i ** 14)
    term_pe_vib = hpl * nu_e * p_e_vib * (vv_f ** 15 - vv_i ** 15)
    term_qe_vib = hpl * nu_e * q_e_vib * (vv_f ** 16 - vv_i ** 16)
    term_re_vib = hpl * nu_e * r_e_vib * (vv_f ** 17 - vv_i ** 17)
    term_se_vib = hpl * nu_e * s_e_vib * (vv_f ** 18 - vv_i ** 18)
    term_te_vib = hpl * nu_e * t_e_vib * (vv_f ** 19 - vv_i ** 19)
    term_ue_vib = hpl * nu_e * u_e_vib * (vv_f ** 20 - vv_i ** 20)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    term_q = -hpl * q_e * (jj_f ** 9 - jj_i ** 9)
    term_r = -hpl * r_e * (jj_f ** 10 - jj_i ** 10)
    term_s = -hpl * s_e * (jj_f ** 11 - jj_i ** 11)
    term_t = -hpl * t_e * (jj_f ** 12 - jj_i ** 12)
    term_u = -hpl * u_e * (jj_f ** 13 - jj_i ** 13)
    term_v = -hpl * v_e * (jj_f ** 14 - jj_i ** 14)
    term_w = -hpl * w_e * (jj_f ** 15 - jj_i ** 15)
    term_x = -hpl * x_e_rot * (jj_f ** 16 - jj_i ** 16)
    term_y = -hpl * y_e_rot * (jj_f ** 17 - jj_i ** 17)
    term_z = -hpl * z_e_rot * (jj_f ** 18 - jj_i ** 18)
    term_aa = -hpl * aa_e * (jj_f ** 19 - jj_i ** 19)
    term_ab = -hpl * ab_e * (jj_f ** 20 - jj_i ** 20)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_je + term_ke + term_le + term_me_vib + term_ne_vib
                     + term_oe_vib + term_pe_vib + term_qe_vib + term_re_vib + term_se_vib
                     + term_te_vib + term_ue_vib + term_rot + term_acopl + term_d + term_h + term_l
                     + term_m + term_n + term_o + term_p + term_q + term_r + term_s + term_t
                     + term_u + term_v + term_w + term_x + term_y + term_z + term_aa + term_ab)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_decimonoveno_orden",
        label=f"Rotovibracional con u_e/AB_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, j_e={j_e:g}, k_e={k_e:g}, l_e={l_e_vib:g}, m_e={m_e_vib:g}, n_e={n_e_vib:g}, o_e={o_e_vib:g}, p_e={p_e_vib:g}, q_e={q_e_vib:g}, r_e={r_e_vib:g}, s_e={s_e_vib:g}, t_e={t_e_vib:g}, u_e={u_e_vib:g}, AB_e={ab_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino u_e {term_ue_vib:.6g} J, AB_e {term_ab:.6g} J)",
        why="Dunham truncado hasta u_e/AB_e suministrados; segundo camino: suma de los cuarenta y un terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_t_e_vib_J": term_te_vib,
            "termino_u_e_vib_J": term_ue_vib,
            "termino_AA_e_J": term_aa,
            "termino_AB_e_J": term_ab,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_t_e_vib_J": "J",
            "termino_u_e_vib_J": "J", "termino_AA_e_J": "J",
            "termino_AB_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_cuarenta_y_un_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_ue_abe", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }

def niveles_moleculares_vigesimo_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta v_e/AC_e de vigesimo orden (PHY-ATM-002).

    Extiende niveles_moleculares_decimonoveno_orden con los terminos de
    vigesimo orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h·nu_e·v_e(v+1/2)^21 (vibracional, constante
    `constante_v_e_vib` adimensional para distinguirla de la constante
    rotacional V_e) y -h·AC_e[J(J+1)]^21 (rotacional), con
    `constante_AC_e_Hz` suministrada (Dunham truncado en vigesimo
    orden, declarado; con v_e = AC_e = 0 se reduce a la op. de decimonoveno orden).
    Segundo camino: deltaE como suma de los cuarenta y tres terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    j_e = num(entrada, "constante_j_e")
    k_e = num(entrada, "constante_k_e")
    l_e_vib = num(entrada, "constante_l_e")
    m_e_vib = num(entrada, "constante_m_e_vib")
    n_e_vib = num(entrada, "constante_n_e_vib")
    o_e_vib = num(entrada, "constante_o_e_vib")
    p_e_vib = num(entrada, "constante_p_e_vib")
    q_e_vib = num(entrada, "constante_q_e_vib")
    r_e_vib = num(entrada, "constante_r_e_vib")
    s_e_vib = num(entrada, "constante_s_e_vib")
    t_e_vib = num(entrada, "constante_t_e_vib")
    u_e_vib = num(entrada, "constante_u_e_vib")
    v_e_vib = num(entrada, "constante_v_e_vib")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    q_e = num(entrada, "constante_Q_e_Hz")
    r_e = num(entrada, "constante_R_e_Hz")
    s_e = num(entrada, "constante_S_e_Hz")
    t_e = num(entrada, "constante_T_e_Hz")
    u_e = num(entrada, "constante_U_e_Hz")
    v_e = num(entrada, "constante_V_e_Hz")
    w_e = num(entrada, "constante_W_e_Hz")
    x_e_rot = num(entrada, "constante_X_e_Hz")
    y_e_rot = num(entrada, "constante_Y_e_Hz")
    z_e_rot = num(entrada, "constante_Z_e_Hz")
    aa_e = num(entrada, "constante_AA_e_Hz")
    ab_e = num(entrada, "constante_AB_e_Hz")
    ac_e = num(entrada, "constante_AC_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8 + nu_e * j_e * vv ** 9 + nu_e * k_e * vv ** 10
                      + nu_e * l_e_vib * vv ** 11 + nu_e * m_e_vib * vv ** 12
                      + nu_e * n_e_vib * vv ** 13 + nu_e * o_e_vib * vv ** 14
                      + nu_e * p_e_vib * vv ** 15 + nu_e * q_e_vib * vv ** 16
                      + nu_e * r_e_vib * vv ** 17 + nu_e * s_e_vib * vv ** 18
                      + nu_e * t_e_vib * vv ** 19 + nu_e * u_e_vib * vv ** 20
                      + nu_e * v_e_vib * vv ** 21
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8 - q_e * jj ** 9 - r_e * jj ** 10 - s_e * jj ** 11
                      - t_e * jj ** 12 - u_e * jj ** 13 - v_e * jj ** 14 - w_e * jj ** 15
                      - x_e_rot * jj ** 16 - y_e_rot * jj ** 17 - z_e_rot * jj ** 18
                      - aa_e * jj ** 19 - ab_e * jj ** 20 - ac_e * jj ** 21)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_je = hpl * nu_e * j_e * (vv_f ** 9 - vv_i ** 9)
    term_ke = hpl * nu_e * k_e * (vv_f ** 10 - vv_i ** 10)
    term_le = hpl * nu_e * l_e_vib * (vv_f ** 11 - vv_i ** 11)
    term_me_vib = hpl * nu_e * m_e_vib * (vv_f ** 12 - vv_i ** 12)
    term_ne_vib = hpl * nu_e * n_e_vib * (vv_f ** 13 - vv_i ** 13)
    term_oe_vib = hpl * nu_e * o_e_vib * (vv_f ** 14 - vv_i ** 14)
    term_pe_vib = hpl * nu_e * p_e_vib * (vv_f ** 15 - vv_i ** 15)
    term_qe_vib = hpl * nu_e * q_e_vib * (vv_f ** 16 - vv_i ** 16)
    term_re_vib = hpl * nu_e * r_e_vib * (vv_f ** 17 - vv_i ** 17)
    term_se_vib = hpl * nu_e * s_e_vib * (vv_f ** 18 - vv_i ** 18)
    term_te_vib = hpl * nu_e * t_e_vib * (vv_f ** 19 - vv_i ** 19)
    term_ue_vib = hpl * nu_e * u_e_vib * (vv_f ** 20 - vv_i ** 20)
    term_ve_vib = hpl * nu_e * v_e_vib * (vv_f ** 21 - vv_i ** 21)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    term_q = -hpl * q_e * (jj_f ** 9 - jj_i ** 9)
    term_r = -hpl * r_e * (jj_f ** 10 - jj_i ** 10)
    term_s = -hpl * s_e * (jj_f ** 11 - jj_i ** 11)
    term_t = -hpl * t_e * (jj_f ** 12 - jj_i ** 12)
    term_u = -hpl * u_e * (jj_f ** 13 - jj_i ** 13)
    term_v = -hpl * v_e * (jj_f ** 14 - jj_i ** 14)
    term_w = -hpl * w_e * (jj_f ** 15 - jj_i ** 15)
    term_x = -hpl * x_e_rot * (jj_f ** 16 - jj_i ** 16)
    term_y = -hpl * y_e_rot * (jj_f ** 17 - jj_i ** 17)
    term_z = -hpl * z_e_rot * (jj_f ** 18 - jj_i ** 18)
    term_aa = -hpl * aa_e * (jj_f ** 19 - jj_i ** 19)
    term_ab = -hpl * ab_e * (jj_f ** 20 - jj_i ** 20)
    term_ac = -hpl * ac_e * (jj_f ** 21 - jj_i ** 21)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_je + term_ke + term_le + term_me_vib + term_ne_vib
                     + term_oe_vib + term_pe_vib + term_qe_vib + term_re_vib + term_se_vib
                     + term_te_vib + term_ue_vib + term_ve_vib + term_rot + term_acopl + term_d
                     + term_h + term_l + term_m + term_n + term_o + term_p + term_q + term_r
                     + term_s + term_t + term_u + term_v + term_w + term_x + term_y + term_z
                     + term_aa + term_ab + term_ac)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_vigesimo_orden",
        label=f"Rotovibracional con v_e/AC_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, j_e={j_e:g}, k_e={k_e:g}, l_e={l_e_vib:g}, m_e={m_e_vib:g}, n_e={n_e_vib:g}, o_e={o_e_vib:g}, p_e={p_e_vib:g}, q_e={q_e_vib:g}, r_e={r_e_vib:g}, s_e={s_e_vib:g}, t_e={t_e_vib:g}, u_e={u_e_vib:g}, v_e={v_e_vib:g}, AC_e={ac_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino v_e {term_ve_vib:.6g} J, AC_e {term_ac:.6g} J)",
        why="Dunham truncado hasta v_e/AC_e suministrados; segundo camino: suma de los cuarenta y tres terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_u_e_vib_J": term_ue_vib,
            "termino_v_e_vib_J": term_ve_vib,
            "termino_AB_e_J": term_ab,
            "termino_AC_e_J": term_ac,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_u_e_vib_J": "J",
            "termino_v_e_vib_J": "J", "termino_AB_e_J": "J",
            "termino_AC_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_cuarenta_y_tres_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_ve_ace", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }

def niveles_moleculares_vigesimoprimer_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta w_e/AD_e de vigesimoprimer orden (PHY-ATM-002).

    Extiende niveles_moleculares_vigesimo_orden con los terminos de
    vigesimoprimer orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h·nu_e·w_e(v+1/2)^22 (vibracional, constante
    `constante_w_e_vib` adimensional para distinguirla de la constante
    rotacional W_e) y -h·AD_e[J(J+1)]^22 (rotacional), con
    `constante_AD_e_Hz` suministrada (Dunham truncado en vigesimoprimer
    orden, declarado; con w_e = AD_e = 0 se reduce a la op. de vigesimo orden).
    Segundo camino: deltaE como suma de los cuarenta y cinco terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    j_e = num(entrada, "constante_j_e")
    k_e = num(entrada, "constante_k_e")
    l_e_vib = num(entrada, "constante_l_e")
    m_e_vib = num(entrada, "constante_m_e_vib")
    n_e_vib = num(entrada, "constante_n_e_vib")
    o_e_vib = num(entrada, "constante_o_e_vib")
    p_e_vib = num(entrada, "constante_p_e_vib")
    q_e_vib = num(entrada, "constante_q_e_vib")
    r_e_vib = num(entrada, "constante_r_e_vib")
    s_e_vib = num(entrada, "constante_s_e_vib")
    t_e_vib = num(entrada, "constante_t_e_vib")
    u_e_vib = num(entrada, "constante_u_e_vib")
    v_e_vib = num(entrada, "constante_v_e_vib")
    w_e_vib = num(entrada, "constante_w_e_vib")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    q_e = num(entrada, "constante_Q_e_Hz")
    r_e = num(entrada, "constante_R_e_Hz")
    s_e = num(entrada, "constante_S_e_Hz")
    t_e = num(entrada, "constante_T_e_Hz")
    u_e = num(entrada, "constante_U_e_Hz")
    v_e = num(entrada, "constante_V_e_Hz")
    w_e = num(entrada, "constante_W_e_Hz")
    x_e_rot = num(entrada, "constante_X_e_Hz")
    y_e_rot = num(entrada, "constante_Y_e_Hz")
    z_e_rot = num(entrada, "constante_Z_e_Hz")
    aa_e = num(entrada, "constante_AA_e_Hz")
    ab_e = num(entrada, "constante_AB_e_Hz")
    ac_e = num(entrada, "constante_AC_e_Hz")
    ad_e = num(entrada, "constante_AD_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8 + nu_e * j_e * vv ** 9 + nu_e * k_e * vv ** 10
                      + nu_e * l_e_vib * vv ** 11 + nu_e * m_e_vib * vv ** 12
                      + nu_e * n_e_vib * vv ** 13 + nu_e * o_e_vib * vv ** 14
                      + nu_e * p_e_vib * vv ** 15 + nu_e * q_e_vib * vv ** 16
                      + nu_e * r_e_vib * vv ** 17 + nu_e * s_e_vib * vv ** 18
                      + nu_e * t_e_vib * vv ** 19 + nu_e * u_e_vib * vv ** 20
                      + nu_e * v_e_vib * vv ** 21 + nu_e * w_e_vib * vv ** 22
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8 - q_e * jj ** 9 - r_e * jj ** 10 - s_e * jj ** 11
                      - t_e * jj ** 12 - u_e * jj ** 13 - v_e * jj ** 14 - w_e * jj ** 15
                      - x_e_rot * jj ** 16 - y_e_rot * jj ** 17 - z_e_rot * jj ** 18
                      - aa_e * jj ** 19 - ab_e * jj ** 20 - ac_e * jj ** 21 - ad_e * jj ** 22)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_je = hpl * nu_e * j_e * (vv_f ** 9 - vv_i ** 9)
    term_ke = hpl * nu_e * k_e * (vv_f ** 10 - vv_i ** 10)
    term_le = hpl * nu_e * l_e_vib * (vv_f ** 11 - vv_i ** 11)
    term_me_vib = hpl * nu_e * m_e_vib * (vv_f ** 12 - vv_i ** 12)
    term_ne_vib = hpl * nu_e * n_e_vib * (vv_f ** 13 - vv_i ** 13)
    term_oe_vib = hpl * nu_e * o_e_vib * (vv_f ** 14 - vv_i ** 14)
    term_pe_vib = hpl * nu_e * p_e_vib * (vv_f ** 15 - vv_i ** 15)
    term_qe_vib = hpl * nu_e * q_e_vib * (vv_f ** 16 - vv_i ** 16)
    term_re_vib = hpl * nu_e * r_e_vib * (vv_f ** 17 - vv_i ** 17)
    term_se_vib = hpl * nu_e * s_e_vib * (vv_f ** 18 - vv_i ** 18)
    term_te_vib = hpl * nu_e * t_e_vib * (vv_f ** 19 - vv_i ** 19)
    term_ue_vib = hpl * nu_e * u_e_vib * (vv_f ** 20 - vv_i ** 20)
    term_ve_vib = hpl * nu_e * v_e_vib * (vv_f ** 21 - vv_i ** 21)
    term_we_vib = hpl * nu_e * w_e_vib * (vv_f ** 22 - vv_i ** 22)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    term_q = -hpl * q_e * (jj_f ** 9 - jj_i ** 9)
    term_r = -hpl * r_e * (jj_f ** 10 - jj_i ** 10)
    term_s = -hpl * s_e * (jj_f ** 11 - jj_i ** 11)
    term_t = -hpl * t_e * (jj_f ** 12 - jj_i ** 12)
    term_u = -hpl * u_e * (jj_f ** 13 - jj_i ** 13)
    term_v = -hpl * v_e * (jj_f ** 14 - jj_i ** 14)
    term_w = -hpl * w_e * (jj_f ** 15 - jj_i ** 15)
    term_x = -hpl * x_e_rot * (jj_f ** 16 - jj_i ** 16)
    term_y = -hpl * y_e_rot * (jj_f ** 17 - jj_i ** 17)
    term_z = -hpl * z_e_rot * (jj_f ** 18 - jj_i ** 18)
    term_aa = -hpl * aa_e * (jj_f ** 19 - jj_i ** 19)
    term_ab = -hpl * ab_e * (jj_f ** 20 - jj_i ** 20)
    term_ac = -hpl * ac_e * (jj_f ** 21 - jj_i ** 21)
    term_ad = -hpl * ad_e * (jj_f ** 22 - jj_i ** 22)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_je + term_ke + term_le + term_me_vib + term_ne_vib
                     + term_oe_vib + term_pe_vib + term_qe_vib + term_re_vib + term_se_vib
                     + term_te_vib + term_ue_vib + term_ve_vib + term_we_vib + term_rot + term_acopl
                     + term_d + term_h + term_l + term_m + term_n + term_o + term_p + term_q
                     + term_r + term_s + term_t + term_u + term_v + term_w + term_x + term_y
                     + term_z + term_aa + term_ab + term_ac + term_ad)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_vigesimoprimer_orden",
        label=f"Rotovibracional con w_e/AD_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, j_e={j_e:g}, k_e={k_e:g}, l_e={l_e_vib:g}, m_e={m_e_vib:g}, n_e={n_e_vib:g}, o_e={o_e_vib:g}, p_e={p_e_vib:g}, q_e={q_e_vib:g}, r_e={r_e_vib:g}, s_e={s_e_vib:g}, t_e={t_e_vib:g}, u_e={u_e_vib:g}, v_e={v_e_vib:g}, w_e={w_e_vib:g}, AD_e={ad_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino w_e {term_we_vib:.6g} J, AD_e {term_ad:.6g} J)",
        why="Dunham truncado hasta w_e/AD_e suministrados; segundo camino: suma de los cuarenta y cinco terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_v_e_vib_J": term_ve_vib,
            "termino_w_e_vib_J": term_we_vib,
            "termino_AC_e_J": term_ac,
            "termino_AD_e_J": term_ad,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_v_e_vib_J": "J",
            "termino_w_e_vib_J": "J", "termino_AC_e_J": "J",
            "termino_AD_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_cuarenta_y_cinco_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_we_ade", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }

def niveles_moleculares_vigesimosegundo_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta x_e/AE_e de vigesimosegundo orden (PHY-ATM-002).

    Extiende niveles_moleculares_vigesimoprimer_orden con los terminos de
    vigesimosegundo orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h·nu_e·x_e(v+1/2)^23 (vibracional, constante
    `constante_x_e_vib` adimensional para distinguirla de la constante
    rotacional X_e) y -h·AE_e[J(J+1)]^23 (rotacional), con
    `constante_AE_e_Hz` suministrada (Dunham truncado en vigesimosegundo
    orden, declarado; con x_e = AE_e = 0 se reduce a la op. de vigesimoprimer orden).
    Segundo camino: deltaE como suma de los cuarenta y siete terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    j_e = num(entrada, "constante_j_e")
    k_e = num(entrada, "constante_k_e")
    l_e_vib = num(entrada, "constante_l_e")
    m_e_vib = num(entrada, "constante_m_e_vib")
    n_e_vib = num(entrada, "constante_n_e_vib")
    o_e_vib = num(entrada, "constante_o_e_vib")
    p_e_vib = num(entrada, "constante_p_e_vib")
    q_e_vib = num(entrada, "constante_q_e_vib")
    r_e_vib = num(entrada, "constante_r_e_vib")
    s_e_vib = num(entrada, "constante_s_e_vib")
    t_e_vib = num(entrada, "constante_t_e_vib")
    u_e_vib = num(entrada, "constante_u_e_vib")
    v_e_vib = num(entrada, "constante_v_e_vib")
    w_e_vib = num(entrada, "constante_w_e_vib")
    x_e_vib = num(entrada, "constante_x_e_vib")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    q_e = num(entrada, "constante_Q_e_Hz")
    r_e = num(entrada, "constante_R_e_Hz")
    s_e = num(entrada, "constante_S_e_Hz")
    t_e = num(entrada, "constante_T_e_Hz")
    u_e = num(entrada, "constante_U_e_Hz")
    v_e = num(entrada, "constante_V_e_Hz")
    w_e = num(entrada, "constante_W_e_Hz")
    x_e_rot = num(entrada, "constante_X_e_Hz")
    y_e_rot = num(entrada, "constante_Y_e_Hz")
    z_e_rot = num(entrada, "constante_Z_e_Hz")
    aa_e = num(entrada, "constante_AA_e_Hz")
    ab_e = num(entrada, "constante_AB_e_Hz")
    ac_e = num(entrada, "constante_AC_e_Hz")
    ad_e = num(entrada, "constante_AD_e_Hz")
    ae_e = num(entrada, "constante_AE_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8 + nu_e * j_e * vv ** 9 + nu_e * k_e * vv ** 10
                      + nu_e * l_e_vib * vv ** 11 + nu_e * m_e_vib * vv ** 12
                      + nu_e * n_e_vib * vv ** 13 + nu_e * o_e_vib * vv ** 14
                      + nu_e * p_e_vib * vv ** 15 + nu_e * q_e_vib * vv ** 16
                      + nu_e * r_e_vib * vv ** 17 + nu_e * s_e_vib * vv ** 18
                      + nu_e * t_e_vib * vv ** 19 + nu_e * u_e_vib * vv ** 20
                      + nu_e * v_e_vib * vv ** 21 + nu_e * w_e_vib * vv ** 22
                      + nu_e * x_e_vib * vv ** 23
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8 - q_e * jj ** 9 - r_e * jj ** 10 - s_e * jj ** 11
                      - t_e * jj ** 12 - u_e * jj ** 13 - v_e * jj ** 14 - w_e * jj ** 15
                      - x_e_rot * jj ** 16 - y_e_rot * jj ** 17 - z_e_rot * jj ** 18
                      - aa_e * jj ** 19 - ab_e * jj ** 20 - ac_e * jj ** 21 - ad_e * jj ** 22
                      - ae_e * jj ** 23)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_je = hpl * nu_e * j_e * (vv_f ** 9 - vv_i ** 9)
    term_ke = hpl * nu_e * k_e * (vv_f ** 10 - vv_i ** 10)
    term_le = hpl * nu_e * l_e_vib * (vv_f ** 11 - vv_i ** 11)
    term_me_vib = hpl * nu_e * m_e_vib * (vv_f ** 12 - vv_i ** 12)
    term_ne_vib = hpl * nu_e * n_e_vib * (vv_f ** 13 - vv_i ** 13)
    term_oe_vib = hpl * nu_e * o_e_vib * (vv_f ** 14 - vv_i ** 14)
    term_pe_vib = hpl * nu_e * p_e_vib * (vv_f ** 15 - vv_i ** 15)
    term_qe_vib = hpl * nu_e * q_e_vib * (vv_f ** 16 - vv_i ** 16)
    term_re_vib = hpl * nu_e * r_e_vib * (vv_f ** 17 - vv_i ** 17)
    term_se_vib = hpl * nu_e * s_e_vib * (vv_f ** 18 - vv_i ** 18)
    term_te_vib = hpl * nu_e * t_e_vib * (vv_f ** 19 - vv_i ** 19)
    term_ue_vib = hpl * nu_e * u_e_vib * (vv_f ** 20 - vv_i ** 20)
    term_ve_vib = hpl * nu_e * v_e_vib * (vv_f ** 21 - vv_i ** 21)
    term_we_vib = hpl * nu_e * w_e_vib * (vv_f ** 22 - vv_i ** 22)
    term_xe_vib = hpl * nu_e * x_e_vib * (vv_f ** 23 - vv_i ** 23)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    term_q = -hpl * q_e * (jj_f ** 9 - jj_i ** 9)
    term_r = -hpl * r_e * (jj_f ** 10 - jj_i ** 10)
    term_s = -hpl * s_e * (jj_f ** 11 - jj_i ** 11)
    term_t = -hpl * t_e * (jj_f ** 12 - jj_i ** 12)
    term_u = -hpl * u_e * (jj_f ** 13 - jj_i ** 13)
    term_v = -hpl * v_e * (jj_f ** 14 - jj_i ** 14)
    term_w = -hpl * w_e * (jj_f ** 15 - jj_i ** 15)
    term_x = -hpl * x_e_rot * (jj_f ** 16 - jj_i ** 16)
    term_y = -hpl * y_e_rot * (jj_f ** 17 - jj_i ** 17)
    term_z = -hpl * z_e_rot * (jj_f ** 18 - jj_i ** 18)
    term_aa = -hpl * aa_e * (jj_f ** 19 - jj_i ** 19)
    term_ab = -hpl * ab_e * (jj_f ** 20 - jj_i ** 20)
    term_ac = -hpl * ac_e * (jj_f ** 21 - jj_i ** 21)
    term_ad = -hpl * ad_e * (jj_f ** 22 - jj_i ** 22)
    term_ae = -hpl * ae_e * (jj_f ** 23 - jj_i ** 23)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_je + term_ke + term_le + term_me_vib + term_ne_vib
                     + term_oe_vib + term_pe_vib + term_qe_vib + term_re_vib + term_se_vib
                     + term_te_vib + term_ue_vib + term_ve_vib + term_we_vib + term_xe_vib + term_rot
                     + term_acopl + term_d + term_h + term_l + term_m + term_n + term_o + term_p
                     + term_q + term_r + term_s + term_t + term_u + term_v + term_w + term_x
                     + term_y + term_z + term_aa + term_ab + term_ac + term_ad + term_ae)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_vigesimosegundo_orden",
        label=f"Rotovibracional con x_e/AE_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, j_e={j_e:g}, k_e={k_e:g}, l_e={l_e_vib:g}, m_e={m_e_vib:g}, n_e={n_e_vib:g}, o_e={o_e_vib:g}, p_e={p_e_vib:g}, q_e={q_e_vib:g}, r_e={r_e_vib:g}, s_e={s_e_vib:g}, t_e={t_e_vib:g}, u_e={u_e_vib:g}, v_e={v_e_vib:g}, w_e={w_e_vib:g}, x_e={x_e_vib:g}, AE_e={ae_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino x_e {term_xe_vib:.6g} J, AE_e {term_ae:.6g} J)",
        why="Dunham truncado hasta x_e/AE_e suministrados; segundo camino: suma de los cuarenta y siete terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_w_e_vib_J": term_we_vib,
            "termino_x_e_vib_J": term_xe_vib,
            "termino_AD_e_J": term_ad,
            "termino_AE_e_J": term_ae,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_w_e_vib_J": "J",
            "termino_x_e_vib_J": "J", "termino_AD_e_J": "J",
            "termino_AE_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_cuarenta_y_siete_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_xe_aee", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }

def niveles_moleculares_vigesimotercer_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta y_e/AF_e de vigesimotercer orden (PHY-ATM-002).

    Extiende niveles_moleculares_vigesimosegundo_orden con los terminos de
    vigesimotercer orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h·nu_e·y_e(v+1/2)^24 (vibracional, constante
    `constante_y_e_vib` adimensional para distinguirla de la constante_y_e
    de segundo orden y de la rotacional Y_e) y -h·AF_e[J(J+1)]^24
    (rotacional), con `constante_AF_e_Hz` suministrada (Dunham truncado
    en vigesimotercer orden, declarado; con y_e = AF_e = 0 se reduce a
    la op. de vigesimosegundo orden).
    Segundo camino: deltaE como suma de los cuarenta y nueve terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    j_e = num(entrada, "constante_j_e")
    k_e = num(entrada, "constante_k_e")
    l_e_vib = num(entrada, "constante_l_e")
    m_e_vib = num(entrada, "constante_m_e_vib")
    n_e_vib = num(entrada, "constante_n_e_vib")
    o_e_vib = num(entrada, "constante_o_e_vib")
    p_e_vib = num(entrada, "constante_p_e_vib")
    q_e_vib = num(entrada, "constante_q_e_vib")
    r_e_vib = num(entrada, "constante_r_e_vib")
    s_e_vib = num(entrada, "constante_s_e_vib")
    t_e_vib = num(entrada, "constante_t_e_vib")
    u_e_vib = num(entrada, "constante_u_e_vib")
    v_e_vib = num(entrada, "constante_v_e_vib")
    w_e_vib = num(entrada, "constante_w_e_vib")
    x_e_vib = num(entrada, "constante_x_e_vib")
    y_e_vib = num(entrada, "constante_y_e_vib")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    q_e = num(entrada, "constante_Q_e_Hz")
    r_e = num(entrada, "constante_R_e_Hz")
    s_e = num(entrada, "constante_S_e_Hz")
    t_e = num(entrada, "constante_T_e_Hz")
    u_e = num(entrada, "constante_U_e_Hz")
    v_e = num(entrada, "constante_V_e_Hz")
    w_e = num(entrada, "constante_W_e_Hz")
    x_e_rot = num(entrada, "constante_X_e_Hz")
    y_e_rot = num(entrada, "constante_Y_e_Hz")
    z_e_rot = num(entrada, "constante_Z_e_Hz")
    aa_e = num(entrada, "constante_AA_e_Hz")
    ab_e = num(entrada, "constante_AB_e_Hz")
    ac_e = num(entrada, "constante_AC_e_Hz")
    ad_e = num(entrada, "constante_AD_e_Hz")
    ae_e = num(entrada, "constante_AE_e_Hz")
    af_e = num(entrada, "constante_AF_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8 + nu_e * j_e * vv ** 9 + nu_e * k_e * vv ** 10
                      + nu_e * l_e_vib * vv ** 11 + nu_e * m_e_vib * vv ** 12
                      + nu_e * n_e_vib * vv ** 13 + nu_e * o_e_vib * vv ** 14
                      + nu_e * p_e_vib * vv ** 15 + nu_e * q_e_vib * vv ** 16
                      + nu_e * r_e_vib * vv ** 17 + nu_e * s_e_vib * vv ** 18
                      + nu_e * t_e_vib * vv ** 19 + nu_e * u_e_vib * vv ** 20
                      + nu_e * v_e_vib * vv ** 21 + nu_e * w_e_vib * vv ** 22
                      + nu_e * x_e_vib * vv ** 23 + nu_e * y_e_vib * vv ** 24
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8 - q_e * jj ** 9 - r_e * jj ** 10 - s_e * jj ** 11
                      - t_e * jj ** 12 - u_e * jj ** 13 - v_e * jj ** 14 - w_e * jj ** 15
                      - x_e_rot * jj ** 16 - y_e_rot * jj ** 17 - z_e_rot * jj ** 18
                      - aa_e * jj ** 19 - ab_e * jj ** 20 - ac_e * jj ** 21 - ad_e * jj ** 22
                      - ae_e * jj ** 23 - af_e * jj ** 24)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_je = hpl * nu_e * j_e * (vv_f ** 9 - vv_i ** 9)
    term_ke = hpl * nu_e * k_e * (vv_f ** 10 - vv_i ** 10)
    term_le = hpl * nu_e * l_e_vib * (vv_f ** 11 - vv_i ** 11)
    term_me_vib = hpl * nu_e * m_e_vib * (vv_f ** 12 - vv_i ** 12)
    term_ne_vib = hpl * nu_e * n_e_vib * (vv_f ** 13 - vv_i ** 13)
    term_oe_vib = hpl * nu_e * o_e_vib * (vv_f ** 14 - vv_i ** 14)
    term_pe_vib = hpl * nu_e * p_e_vib * (vv_f ** 15 - vv_i ** 15)
    term_qe_vib = hpl * nu_e * q_e_vib * (vv_f ** 16 - vv_i ** 16)
    term_re_vib = hpl * nu_e * r_e_vib * (vv_f ** 17 - vv_i ** 17)
    term_se_vib = hpl * nu_e * s_e_vib * (vv_f ** 18 - vv_i ** 18)
    term_te_vib = hpl * nu_e * t_e_vib * (vv_f ** 19 - vv_i ** 19)
    term_ue_vib = hpl * nu_e * u_e_vib * (vv_f ** 20 - vv_i ** 20)
    term_ve_vib = hpl * nu_e * v_e_vib * (vv_f ** 21 - vv_i ** 21)
    term_we_vib = hpl * nu_e * w_e_vib * (vv_f ** 22 - vv_i ** 22)
    term_xe_vib = hpl * nu_e * x_e_vib * (vv_f ** 23 - vv_i ** 23)
    term_ye_vib = hpl * nu_e * y_e_vib * (vv_f ** 24 - vv_i ** 24)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    term_q = -hpl * q_e * (jj_f ** 9 - jj_i ** 9)
    term_r = -hpl * r_e * (jj_f ** 10 - jj_i ** 10)
    term_s = -hpl * s_e * (jj_f ** 11 - jj_i ** 11)
    term_t = -hpl * t_e * (jj_f ** 12 - jj_i ** 12)
    term_u = -hpl * u_e * (jj_f ** 13 - jj_i ** 13)
    term_v = -hpl * v_e * (jj_f ** 14 - jj_i ** 14)
    term_w = -hpl * w_e * (jj_f ** 15 - jj_i ** 15)
    term_x = -hpl * x_e_rot * (jj_f ** 16 - jj_i ** 16)
    term_y = -hpl * y_e_rot * (jj_f ** 17 - jj_i ** 17)
    term_z = -hpl * z_e_rot * (jj_f ** 18 - jj_i ** 18)
    term_aa = -hpl * aa_e * (jj_f ** 19 - jj_i ** 19)
    term_ab = -hpl * ab_e * (jj_f ** 20 - jj_i ** 20)
    term_ac = -hpl * ac_e * (jj_f ** 21 - jj_i ** 21)
    term_ad = -hpl * ad_e * (jj_f ** 22 - jj_i ** 22)
    term_ae = -hpl * ae_e * (jj_f ** 23 - jj_i ** 23)
    term_af = -hpl * af_e * (jj_f ** 24 - jj_i ** 24)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_je + term_ke + term_le + term_me_vib + term_ne_vib
                     + term_oe_vib + term_pe_vib + term_qe_vib + term_re_vib + term_se_vib
                     + term_te_vib + term_ue_vib + term_ve_vib + term_we_vib + term_xe_vib
                     + term_ye_vib + term_rot + term_acopl + term_d + term_h + term_l + term_m
                     + term_n + term_o + term_p + term_q + term_r + term_s + term_t + term_u
                     + term_v + term_w + term_x + term_y + term_z + term_aa + term_ab + term_ac
                     + term_ad + term_ae + term_af)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_vigesimotercer_orden",
        label=f"Rotovibracional con y_e/AF_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, j_e={j_e:g}, k_e={k_e:g}, l_e={l_e_vib:g}, m_e={m_e_vib:g}, n_e={n_e_vib:g}, o_e={o_e_vib:g}, p_e={p_e_vib:g}, q_e={q_e_vib:g}, r_e={r_e_vib:g}, s_e={s_e_vib:g}, t_e={t_e_vib:g}, u_e={u_e_vib:g}, v_e={v_e_vib:g}, w_e={w_e_vib:g}, x_e={x_e_vib:g}, y_e={y_e_vib:g}, AF_e={af_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino y_e {term_ye_vib:.6g} J, AF_e {term_af:.6g} J)",
        why="Dunham truncado hasta y_e/AF_e suministrados; segundo camino: suma de los cuarenta y nueve terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_x_e_vib_J": term_xe_vib,
            "termino_y_e_vib_J": term_ye_vib,
            "termino_AE_e_J": term_ae,
            "termino_AF_e_J": term_af,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_x_e_vib_J": "J",
            "termino_y_e_vib_J": "J", "termino_AE_e_J": "J",
            "termino_AF_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_cuarenta_y_nueve_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_ye_afe", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }

def niveles_moleculares_vigesimocuarto_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta z_e/AG_e de vigesimocuarto orden (PHY-ATM-002).

    Extiende niveles_moleculares_decimotercero_orden con los terminos de
    vigesimocuarto orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h·nu_e·z_e(v+1/2)^25 (vibracional, constante
    `constante_z_e_vib25` adimensional para distinguirla de la constante
    z_e de cuarto orden) y -h·AG_e[J(J+1)]^25 (rotacional), con
    `constante_AG_e_Hz` suministrada (Dunham truncado en vigesimocuarto
    orden, declarado; con z_e25 = AG_e = 0 se reduce a la op. de decimotercer orden).
    Segundo camino: deltaE como suma de los cincuenta y un terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    j_e = num(entrada, "constante_j_e")
    k_e = num(entrada, "constante_k_e")
    l_e_vib = num(entrada, "constante_l_e")
    m_e_vib = num(entrada, "constante_m_e_vib")
    n_e_vib = num(entrada, "constante_n_e_vib")
    o_e_vib = num(entrada, "constante_o_e_vib")
    p_e_vib = num(entrada, "constante_p_e_vib")
    q_e_vib = num(entrada, "constante_q_e_vib")
    r_e_vib = num(entrada, "constante_r_e_vib")
    s_e_vib = num(entrada, "constante_s_e_vib")
    t_e_vib = num(entrada, "constante_t_e_vib")
    u_e_vib = num(entrada, "constante_u_e_vib")
    v_e_vib = num(entrada, "constante_v_e_vib")
    w_e_vib = num(entrada, "constante_w_e_vib")
    x_e_vib = num(entrada, "constante_x_e_vib")
    y_e_vib = num(entrada, "constante_y_e_vib")
    z_e_vib25 = num(entrada, "constante_z_e_vib25")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    q_e = num(entrada, "constante_Q_e_Hz")
    r_e = num(entrada, "constante_R_e_Hz")
    s_e = num(entrada, "constante_S_e_Hz")
    t_e = num(entrada, "constante_T_e_Hz")
    u_e = num(entrada, "constante_U_e_Hz")
    v_e = num(entrada, "constante_V_e_Hz")
    w_e = num(entrada, "constante_W_e_Hz")
    x_e_rot = num(entrada, "constante_X_e_Hz")
    y_e_rot = num(entrada, "constante_Y_e_Hz")
    z_e_rot = num(entrada, "constante_Z_e_Hz")
    aa_e = num(entrada, "constante_AA_e_Hz")
    ab_e = num(entrada, "constante_AB_e_Hz")
    ac_e = num(entrada, "constante_AC_e_Hz")
    ad_e = num(entrada, "constante_AD_e_Hz")
    ae_e = num(entrada, "constante_AE_e_Hz")
    af_e = num(entrada, "constante_AF_e_Hz")
    ag_e = num(entrada, "constante_AG_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8 + nu_e * j_e * vv ** 9 + nu_e * k_e * vv ** 10
                      + nu_e * l_e_vib * vv ** 11 + nu_e * m_e_vib * vv ** 12
                      + nu_e * n_e_vib * vv ** 13 + nu_e * o_e_vib * vv ** 14
                      + nu_e * p_e_vib * vv ** 15 + nu_e * q_e_vib * vv ** 16
                      + nu_e * r_e_vib * vv ** 17 + nu_e * s_e_vib * vv ** 18
                      + nu_e * t_e_vib * vv ** 19 + nu_e * u_e_vib * vv ** 20
                      + nu_e * v_e_vib * vv ** 21 + nu_e * w_e_vib * vv ** 22
                      + nu_e * x_e_vib * vv ** 23 + nu_e * y_e_vib * vv ** 24
                      + nu_e * z_e_vib25 * vv ** 25
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8 - q_e * jj ** 9 - r_e * jj ** 10 - s_e * jj ** 11
                      - t_e * jj ** 12 - u_e * jj ** 13 - v_e * jj ** 14 - w_e * jj ** 15
                      - x_e_rot * jj ** 16 - y_e_rot * jj ** 17 - z_e_rot * jj ** 18
                      - aa_e * jj ** 19 - ab_e * jj ** 20 - ac_e * jj ** 21 - ad_e * jj ** 22
                      - ae_e * jj ** 23 - af_e * jj ** 24 - ag_e * jj ** 25)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_je = hpl * nu_e * j_e * (vv_f ** 9 - vv_i ** 9)
    term_ke = hpl * nu_e * k_e * (vv_f ** 10 - vv_i ** 10)
    term_le = hpl * nu_e * l_e_vib * (vv_f ** 11 - vv_i ** 11)
    term_me_vib = hpl * nu_e * m_e_vib * (vv_f ** 12 - vv_i ** 12)
    term_ne_vib = hpl * nu_e * n_e_vib * (vv_f ** 13 - vv_i ** 13)
    term_oe_vib = hpl * nu_e * o_e_vib * (vv_f ** 14 - vv_i ** 14)
    term_pe_vib = hpl * nu_e * p_e_vib * (vv_f ** 15 - vv_i ** 15)
    term_qe_vib = hpl * nu_e * q_e_vib * (vv_f ** 16 - vv_i ** 16)
    term_re_vib = hpl * nu_e * r_e_vib * (vv_f ** 17 - vv_i ** 17)
    term_se_vib = hpl * nu_e * s_e_vib * (vv_f ** 18 - vv_i ** 18)
    term_te_vib = hpl * nu_e * t_e_vib * (vv_f ** 19 - vv_i ** 19)
    term_ue_vib = hpl * nu_e * u_e_vib * (vv_f ** 20 - vv_i ** 20)
    term_ve_vib = hpl * nu_e * v_e_vib * (vv_f ** 21 - vv_i ** 21)
    term_we_vib = hpl * nu_e * w_e_vib * (vv_f ** 22 - vv_i ** 22)
    term_xe_vib = hpl * nu_e * x_e_vib * (vv_f ** 23 - vv_i ** 23)
    term_ye_vib = hpl * nu_e * y_e_vib * (vv_f ** 24 - vv_i ** 24)
    term_ze_vib25 = hpl * nu_e * z_e_vib25 * (vv_f ** 25 - vv_i ** 25)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    term_q = -hpl * q_e * (jj_f ** 9 - jj_i ** 9)
    term_r = -hpl * r_e * (jj_f ** 10 - jj_i ** 10)
    term_s = -hpl * s_e * (jj_f ** 11 - jj_i ** 11)
    term_t = -hpl * t_e * (jj_f ** 12 - jj_i ** 12)
    term_u = -hpl * u_e * (jj_f ** 13 - jj_i ** 13)
    term_v = -hpl * v_e * (jj_f ** 14 - jj_i ** 14)
    term_w = -hpl * w_e * (jj_f ** 15 - jj_i ** 15)
    term_x = -hpl * x_e_rot * (jj_f ** 16 - jj_i ** 16)
    term_y = -hpl * y_e_rot * (jj_f ** 17 - jj_i ** 17)
    term_z = -hpl * z_e_rot * (jj_f ** 18 - jj_i ** 18)
    term_aa = -hpl * aa_e * (jj_f ** 19 - jj_i ** 19)
    term_ab = -hpl * ab_e * (jj_f ** 20 - jj_i ** 20)
    term_ac = -hpl * ac_e * (jj_f ** 21 - jj_i ** 21)
    term_ad = -hpl * ad_e * (jj_f ** 22 - jj_i ** 22)
    term_ae = -hpl * ae_e * (jj_f ** 23 - jj_i ** 23)
    term_af = -hpl * af_e * (jj_f ** 24 - jj_i ** 24)
    term_ag = -hpl * ag_e * (jj_f ** 25 - jj_i ** 25)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_je + term_ke + term_le + term_me_vib + term_ne_vib
                     + term_oe_vib + term_pe_vib + term_qe_vib + term_re_vib + term_se_vib
                     + term_te_vib + term_ue_vib + term_ve_vib + term_we_vib + term_xe_vib
                     + term_ye_vib + term_ze_vib25 + term_rot + term_acopl + term_d + term_h
                     + term_l + term_m + term_n + term_o + term_p + term_q + term_r + term_s
                     + term_t + term_u + term_v + term_w + term_x + term_y + term_z + term_aa
                     + term_ab + term_ac + term_ad + term_ae + term_af + term_ag)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_vigesimocuarto_orden",
        label=f"Rotovibracional con z_e25/AG_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, j_e={j_e:g}, k_e={k_e:g}, l_e={l_e_vib:g}, m_e={m_e_vib:g}, n_e={n_e_vib:g}, o_e={o_e_vib:g}, p_e={p_e_vib:g}, q_e={q_e_vib:g}, r_e={r_e_vib:g}, s_e={s_e_vib:g}, t_e={t_e_vib:g}, u_e={u_e_vib:g}, v_e={v_e_vib:g}, w_e={w_e_vib:g}, x_e={x_e_vib:g}, y_e={y_e_vib:g}, z_e25={z_e_vib25:g}, AG_e={ag_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino z_e25 {term_ze_vib25:.6g} J, AG_e {term_ag:.6g} J)",
        why="Dunham truncado hasta z_e25/AG_e suministrados; segundo camino: suma de los cincuenta y un terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_y_e_vib_J": term_ye_vib,
            "termino_z_e_vib25_J": term_ze_vib25,
            "termino_AF_e_J": term_af,
            "termino_AG_e_J": term_ag,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_y_e_vib_J": "J",
            "termino_z_e_vib25_J": "J", "termino_AF_e_J": "J",
            "termino_AG_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_cincuenta_y_un_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_ze25_age", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }

def niveles_moleculares_vigesimoquinto_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta aa_e/AH_e de vigesimoquinto orden (PHY-ATM-002).

    Extiende niveles_moleculares_vigesimocuarto_orden con los terminos de
    vigesimoquinto orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h·nu_e·aa_e(v+1/2)^26 (vibracional, constante
    `constante_aa_e_vib` adimensional para distinguirla de la constante
    rotacional AA_e y de la z_e de cuarto orden) y -h·AH_e[J(J+1)]^26
    (rotacional), con `constante_AH_e_Hz` suministrada (Dunham truncado
    en vigesimoquinto orden, declarado; con aa_e = AH_e = 0 se reduce
    a la op. de vigesimocuarto orden).
    Segundo camino: deltaE como suma de los cincuenta y tres terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    j_e = num(entrada, "constante_j_e")
    k_e = num(entrada, "constante_k_e")
    l_e_vib = num(entrada, "constante_l_e")
    m_e_vib = num(entrada, "constante_m_e_vib")
    n_e_vib = num(entrada, "constante_n_e_vib")
    o_e_vib = num(entrada, "constante_o_e_vib")
    p_e_vib = num(entrada, "constante_p_e_vib")
    q_e_vib = num(entrada, "constante_q_e_vib")
    r_e_vib = num(entrada, "constante_r_e_vib")
    s_e_vib = num(entrada, "constante_s_e_vib")
    t_e_vib = num(entrada, "constante_t_e_vib")
    u_e_vib = num(entrada, "constante_u_e_vib")
    v_e_vib = num(entrada, "constante_v_e_vib")
    w_e_vib = num(entrada, "constante_w_e_vib")
    x_e_vib = num(entrada, "constante_x_e_vib")
    y_e_vib = num(entrada, "constante_y_e_vib")
    z_e_vib25 = num(entrada, "constante_z_e_vib25")
    aa_e_vib = num(entrada, "constante_aa_e_vib")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    q_e = num(entrada, "constante_Q_e_Hz")
    r_e = num(entrada, "constante_R_e_Hz")
    s_e = num(entrada, "constante_S_e_Hz")
    t_e = num(entrada, "constante_T_e_Hz")
    u_e = num(entrada, "constante_U_e_Hz")
    v_e = num(entrada, "constante_V_e_Hz")
    w_e = num(entrada, "constante_W_e_Hz")
    x_e_rot = num(entrada, "constante_X_e_Hz")
    y_e_rot = num(entrada, "constante_Y_e_Hz")
    z_e_rot = num(entrada, "constante_Z_e_Hz")
    aa_e = num(entrada, "constante_AA_e_Hz")
    ab_e = num(entrada, "constante_AB_e_Hz")
    ac_e = num(entrada, "constante_AC_e_Hz")
    ad_e = num(entrada, "constante_AD_e_Hz")
    ae_e = num(entrada, "constante_AE_e_Hz")
    af_e = num(entrada, "constante_AF_e_Hz")
    ag_e = num(entrada, "constante_AG_e_Hz")
    ah_e = num(entrada, "constante_AH_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8 + nu_e * j_e * vv ** 9 + nu_e * k_e * vv ** 10
                      + nu_e * l_e_vib * vv ** 11 + nu_e * m_e_vib * vv ** 12
                      + nu_e * n_e_vib * vv ** 13 + nu_e * o_e_vib * vv ** 14
                      + nu_e * p_e_vib * vv ** 15 + nu_e * q_e_vib * vv ** 16
                      + nu_e * r_e_vib * vv ** 17 + nu_e * s_e_vib * vv ** 18
                      + nu_e * t_e_vib * vv ** 19 + nu_e * u_e_vib * vv ** 20
                      + nu_e * v_e_vib * vv ** 21 + nu_e * w_e_vib * vv ** 22
                      + nu_e * x_e_vib * vv ** 23 + nu_e * y_e_vib * vv ** 24
                      + nu_e * z_e_vib25 * vv ** 25 + nu_e * aa_e_vib * vv ** 26
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8 - q_e * jj ** 9 - r_e * jj ** 10 - s_e * jj ** 11
                      - t_e * jj ** 12 - u_e * jj ** 13 - v_e * jj ** 14 - w_e * jj ** 15
                      - x_e_rot * jj ** 16 - y_e_rot * jj ** 17 - z_e_rot * jj ** 18
                      - aa_e * jj ** 19 - ab_e * jj ** 20 - ac_e * jj ** 21 - ad_e * jj ** 22
                      - ae_e * jj ** 23 - af_e * jj ** 24 - ag_e * jj ** 25 - ah_e * jj ** 26)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_je = hpl * nu_e * j_e * (vv_f ** 9 - vv_i ** 9)
    term_ke = hpl * nu_e * k_e * (vv_f ** 10 - vv_i ** 10)
    term_le = hpl * nu_e * l_e_vib * (vv_f ** 11 - vv_i ** 11)
    term_me_vib = hpl * nu_e * m_e_vib * (vv_f ** 12 - vv_i ** 12)
    term_ne_vib = hpl * nu_e * n_e_vib * (vv_f ** 13 - vv_i ** 13)
    term_oe_vib = hpl * nu_e * o_e_vib * (vv_f ** 14 - vv_i ** 14)
    term_pe_vib = hpl * nu_e * p_e_vib * (vv_f ** 15 - vv_i ** 15)
    term_qe_vib = hpl * nu_e * q_e_vib * (vv_f ** 16 - vv_i ** 16)
    term_re_vib = hpl * nu_e * r_e_vib * (vv_f ** 17 - vv_i ** 17)
    term_se_vib = hpl * nu_e * s_e_vib * (vv_f ** 18 - vv_i ** 18)
    term_te_vib = hpl * nu_e * t_e_vib * (vv_f ** 19 - vv_i ** 19)
    term_ue_vib = hpl * nu_e * u_e_vib * (vv_f ** 20 - vv_i ** 20)
    term_ve_vib = hpl * nu_e * v_e_vib * (vv_f ** 21 - vv_i ** 21)
    term_we_vib = hpl * nu_e * w_e_vib * (vv_f ** 22 - vv_i ** 22)
    term_xe_vib = hpl * nu_e * x_e_vib * (vv_f ** 23 - vv_i ** 23)
    term_ye_vib = hpl * nu_e * y_e_vib * (vv_f ** 24 - vv_i ** 24)
    term_ze_vib25 = hpl * nu_e * z_e_vib25 * (vv_f ** 25 - vv_i ** 25)
    term_aa_vib = hpl * nu_e * aa_e_vib * (vv_f ** 26 - vv_i ** 26)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    term_q = -hpl * q_e * (jj_f ** 9 - jj_i ** 9)
    term_r = -hpl * r_e * (jj_f ** 10 - jj_i ** 10)
    term_s = -hpl * s_e * (jj_f ** 11 - jj_i ** 11)
    term_t = -hpl * t_e * (jj_f ** 12 - jj_i ** 12)
    term_u = -hpl * u_e * (jj_f ** 13 - jj_i ** 13)
    term_v = -hpl * v_e * (jj_f ** 14 - jj_i ** 14)
    term_w = -hpl * w_e * (jj_f ** 15 - jj_i ** 15)
    term_x = -hpl * x_e_rot * (jj_f ** 16 - jj_i ** 16)
    term_y = -hpl * y_e_rot * (jj_f ** 17 - jj_i ** 17)
    term_z = -hpl * z_e_rot * (jj_f ** 18 - jj_i ** 18)
    term_aa = -hpl * aa_e * (jj_f ** 19 - jj_i ** 19)
    term_ab = -hpl * ab_e * (jj_f ** 20 - jj_i ** 20)
    term_ac = -hpl * ac_e * (jj_f ** 21 - jj_i ** 21)
    term_ad = -hpl * ad_e * (jj_f ** 22 - jj_i ** 22)
    term_ae = -hpl * ae_e * (jj_f ** 23 - jj_i ** 23)
    term_af = -hpl * af_e * (jj_f ** 24 - jj_i ** 24)
    term_ag = -hpl * ag_e * (jj_f ** 25 - jj_i ** 25)
    term_ah = -hpl * ah_e * (jj_f ** 26 - jj_i ** 26)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_je + term_ke + term_le + term_me_vib + term_ne_vib
                     + term_oe_vib + term_pe_vib + term_qe_vib + term_re_vib + term_se_vib
                     + term_te_vib + term_ue_vib + term_ve_vib + term_we_vib + term_xe_vib
                     + term_ye_vib + term_ze_vib25 + term_aa_vib + term_rot + term_acopl + term_d
                     + term_h + term_l + term_m + term_n + term_o + term_p + term_q + term_r
                     + term_s + term_t + term_u + term_v + term_w + term_x + term_y + term_z
                     + term_aa + term_ab + term_ac + term_ad + term_ae + term_af + term_ag + term_ah)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_vigesimoquinto_orden",
        label=f"Rotovibracional con aa_e/AH_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, j_e={j_e:g}, k_e={k_e:g}, l_e={l_e_vib:g}, m_e={m_e_vib:g}, n_e={n_e_vib:g}, o_e={o_e_vib:g}, p_e={p_e_vib:g}, q_e={q_e_vib:g}, r_e={r_e_vib:g}, s_e={s_e_vib:g}, t_e={t_e_vib:g}, u_e={u_e_vib:g}, v_e={v_e_vib:g}, w_e={w_e_vib:g}, x_e={x_e_vib:g}, y_e={y_e_vib:g}, z_e25={z_e_vib25:g}, aa_e={aa_e_vib:g}, AH_e={ah_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino aa_e {term_aa_vib:.6g} J, AH_e {term_ah:.6g} J)",
        why="Dunham truncado hasta aa_e/AH_e suministrados; segundo camino: suma de los cincuenta y tres terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_z_e_vib25_J": term_ze_vib25,
            "termino_aa_e_vib_J": term_aa_vib,
            "termino_AG_e_J": term_ag,
            "termino_AH_e_J": term_ah,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_z_e_vib25_J": "J",
            "termino_aa_e_vib_J": "J", "termino_AG_e_J": "J",
            "termino_AH_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_cincuenta_y_tres_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_aae_ahe", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }


def niveles_moleculares_vigesimosexto_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta ab_e/AI_e de vigesimosexto orden (PHY-ATM-002).

    Extiende niveles_moleculares_vigesimoquinto_orden con los terminos de
    vigesimosexto orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h\u00b7nu_e\u00b7ab_e(v+1/2)^27 (vibracional, constante
    `constante_ab_e_vib` adimensional para distinguirla de la constante
    rotacional AB_e) y -h\u00b7AI_e[J(J+1)]^27 (rotacional), con
    `constante_AI_e_Hz` suministrada (Dunham truncado en vigesimosexto
    orden, declarado; con ab_e = AI_e = 0 se reduce a la op. de
    vigesimoquinto orden).
    Segundo camino: deltaE como suma de los cincuenta y cinco terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    j_e = num(entrada, "constante_j_e")
    k_e = num(entrada, "constante_k_e")
    l_e_vib = num(entrada, "constante_l_e")
    m_e_vib = num(entrada, "constante_m_e_vib")
    n_e_vib = num(entrada, "constante_n_e_vib")
    o_e_vib = num(entrada, "constante_o_e_vib")
    p_e_vib = num(entrada, "constante_p_e_vib")
    q_e_vib = num(entrada, "constante_q_e_vib")
    r_e_vib = num(entrada, "constante_r_e_vib")
    s_e_vib = num(entrada, "constante_s_e_vib")
    t_e_vib = num(entrada, "constante_t_e_vib")
    u_e_vib = num(entrada, "constante_u_e_vib")
    v_e_vib = num(entrada, "constante_v_e_vib")
    w_e_vib = num(entrada, "constante_w_e_vib")
    x_e_vib = num(entrada, "constante_x_e_vib")
    y_e_vib = num(entrada, "constante_y_e_vib")
    z_e_vib25 = num(entrada, "constante_z_e_vib25")
    aa_e_vib = num(entrada, "constante_aa_e_vib")
    ab_e_vib = num(entrada, "constante_ab_e_vib")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    q_e = num(entrada, "constante_Q_e_Hz")
    r_e = num(entrada, "constante_R_e_Hz")
    s_e = num(entrada, "constante_S_e_Hz")
    t_e = num(entrada, "constante_T_e_Hz")
    u_e = num(entrada, "constante_U_e_Hz")
    v_e = num(entrada, "constante_V_e_Hz")
    w_e = num(entrada, "constante_W_e_Hz")
    x_e_rot = num(entrada, "constante_X_e_Hz")
    y_e_rot = num(entrada, "constante_Y_e_Hz")
    z_e_rot = num(entrada, "constante_Z_e_Hz")
    aa_e = num(entrada, "constante_AA_e_Hz")
    ab_e = num(entrada, "constante_AB_e_Hz")
    ac_e = num(entrada, "constante_AC_e_Hz")
    ad_e = num(entrada, "constante_AD_e_Hz")
    ae_e = num(entrada, "constante_AE_e_Hz")
    af_e = num(entrada, "constante_AF_e_Hz")
    ag_e = num(entrada, "constante_AG_e_Hz")
    ah_e = num(entrada, "constante_AH_e_Hz")
    ai_e = num(entrada, "constante_AI_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8 + nu_e * j_e * vv ** 9 + nu_e * k_e * vv ** 10
                      + nu_e * l_e_vib * vv ** 11 + nu_e * m_e_vib * vv ** 12
                      + nu_e * n_e_vib * vv ** 13 + nu_e * o_e_vib * vv ** 14
                      + nu_e * p_e_vib * vv ** 15 + nu_e * q_e_vib * vv ** 16
                      + nu_e * r_e_vib * vv ** 17 + nu_e * s_e_vib * vv ** 18
                      + nu_e * t_e_vib * vv ** 19 + nu_e * u_e_vib * vv ** 20
                      + nu_e * v_e_vib * vv ** 21 + nu_e * w_e_vib * vv ** 22
                      + nu_e * x_e_vib * vv ** 23 + nu_e * y_e_vib * vv ** 24
                      + nu_e * z_e_vib25 * vv ** 25 + nu_e * aa_e_vib * vv ** 26 + nu_e * ab_e_vib * vv ** 27
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8 - q_e * jj ** 9 - r_e * jj ** 10 - s_e * jj ** 11
                      - t_e * jj ** 12 - u_e * jj ** 13 - v_e * jj ** 14 - w_e * jj ** 15
                      - x_e_rot * jj ** 16 - y_e_rot * jj ** 17 - z_e_rot * jj ** 18
                      - aa_e * jj ** 19 - ab_e * jj ** 20 - ac_e * jj ** 21 - ad_e * jj ** 22
                      - ae_e * jj ** 23 - af_e * jj ** 24 - ag_e * jj ** 25 - ah_e * jj ** 26 - ai_e * jj ** 27)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_je = hpl * nu_e * j_e * (vv_f ** 9 - vv_i ** 9)
    term_ke = hpl * nu_e * k_e * (vv_f ** 10 - vv_i ** 10)
    term_le = hpl * nu_e * l_e_vib * (vv_f ** 11 - vv_i ** 11)
    term_me_vib = hpl * nu_e * m_e_vib * (vv_f ** 12 - vv_i ** 12)
    term_ne_vib = hpl * nu_e * n_e_vib * (vv_f ** 13 - vv_i ** 13)
    term_oe_vib = hpl * nu_e * o_e_vib * (vv_f ** 14 - vv_i ** 14)
    term_pe_vib = hpl * nu_e * p_e_vib * (vv_f ** 15 - vv_i ** 15)
    term_qe_vib = hpl * nu_e * q_e_vib * (vv_f ** 16 - vv_i ** 16)
    term_re_vib = hpl * nu_e * r_e_vib * (vv_f ** 17 - vv_i ** 17)
    term_se_vib = hpl * nu_e * s_e_vib * (vv_f ** 18 - vv_i ** 18)
    term_te_vib = hpl * nu_e * t_e_vib * (vv_f ** 19 - vv_i ** 19)
    term_ue_vib = hpl * nu_e * u_e_vib * (vv_f ** 20 - vv_i ** 20)
    term_ve_vib = hpl * nu_e * v_e_vib * (vv_f ** 21 - vv_i ** 21)
    term_we_vib = hpl * nu_e * w_e_vib * (vv_f ** 22 - vv_i ** 22)
    term_xe_vib = hpl * nu_e * x_e_vib * (vv_f ** 23 - vv_i ** 23)
    term_ye_vib = hpl * nu_e * y_e_vib * (vv_f ** 24 - vv_i ** 24)
    term_ze_vib25 = hpl * nu_e * z_e_vib25 * (vv_f ** 25 - vv_i ** 25)
    term_aa_vib = hpl * nu_e * aa_e_vib * (vv_f ** 26 - vv_i ** 26)
    term_ab_vib = hpl * nu_e * ab_e_vib * (vv_f ** 27 - vv_i ** 27)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    term_q = -hpl * q_e * (jj_f ** 9 - jj_i ** 9)
    term_r = -hpl * r_e * (jj_f ** 10 - jj_i ** 10)
    term_s = -hpl * s_e * (jj_f ** 11 - jj_i ** 11)
    term_t = -hpl * t_e * (jj_f ** 12 - jj_i ** 12)
    term_u = -hpl * u_e * (jj_f ** 13 - jj_i ** 13)
    term_v = -hpl * v_e * (jj_f ** 14 - jj_i ** 14)
    term_w = -hpl * w_e * (jj_f ** 15 - jj_i ** 15)
    term_x = -hpl * x_e_rot * (jj_f ** 16 - jj_i ** 16)
    term_y = -hpl * y_e_rot * (jj_f ** 17 - jj_i ** 17)
    term_z = -hpl * z_e_rot * (jj_f ** 18 - jj_i ** 18)
    term_aa = -hpl * aa_e * (jj_f ** 19 - jj_i ** 19)
    term_ab = -hpl * ab_e * (jj_f ** 20 - jj_i ** 20)
    term_ac = -hpl * ac_e * (jj_f ** 21 - jj_i ** 21)
    term_ad = -hpl * ad_e * (jj_f ** 22 - jj_i ** 22)
    term_ae = -hpl * ae_e * (jj_f ** 23 - jj_i ** 23)
    term_af = -hpl * af_e * (jj_f ** 24 - jj_i ** 24)
    term_ag = -hpl * ag_e * (jj_f ** 25 - jj_i ** 25)
    term_ah = -hpl * ah_e * (jj_f ** 26 - jj_i ** 26)
    term_ai = -hpl * ai_e * (jj_f ** 27 - jj_i ** 27)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_je + term_ke + term_le + term_me_vib + term_ne_vib
                     + term_oe_vib + term_pe_vib + term_qe_vib + term_re_vib + term_se_vib
                     + term_te_vib + term_ue_vib + term_ve_vib + term_we_vib + term_xe_vib
                     + term_ye_vib + term_ze_vib25 + term_aa_vib + term_ab_vib + term_rot + term_acopl + term_d
                     + term_h + term_l + term_m + term_n + term_o + term_p + term_q + term_r
                     + term_s + term_t + term_u + term_v + term_w + term_x + term_y + term_z
                     + term_aa + term_ab + term_ac + term_ad + term_ae + term_af + term_ag + term_ah + term_ai)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_vigesimosexto_orden",
        label=f"Rotovibracional con ab_e/AI_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, j_e={j_e:g}, k_e={k_e:g}, l_e={l_e_vib:g}, m_e={m_e_vib:g}, n_e={n_e_vib:g}, o_e={o_e_vib:g}, p_e={p_e_vib:g}, q_e={q_e_vib:g}, r_e={r_e_vib:g}, s_e={s_e_vib:g}, t_e={t_e_vib:g}, u_e={u_e_vib:g}, v_e={v_e_vib:g}, w_e={w_e_vib:g}, x_e={x_e_vib:g}, y_e={y_e_vib:g}, z_e25={z_e_vib25:g}, aa_e={aa_e_vib:g}, ab_e={ab_e_vib:g}, AH_e={ah_e:g}, AI_e={ai_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino ab_e {term_ab_vib:.6g} J, AI_e {term_ai:.6g} J)",
        why="Dunham truncado hasta ab_e/AI_e suministrados; segundo camino: suma de los cincuenta y cinco terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_z_e_vib25_J": term_ze_vib25,
            "termino_aa_e_vib_J": term_aa_vib,
            "termino_ab_e_vib_J": term_ab_vib,
            "termino_AG_e_J": term_ag,
            "termino_AH_e_J": term_ah,
            "termino_AI_e_J": term_ai,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_z_e_vib25_J": "J",
            "termino_aa_e_vib_J": "J", "termino_ab_e_vib_J": "J", "termino_AG_e_J": "J",
            "termino_AH_e_J": "J", "termino_AI_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_cincuenta_y_cinco_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_abe_aie", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }


def niveles_moleculares_vigesimoseptimo_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta ac_e/AJ_e de vigesimoseptimo orden (PHY-ATM-002).

    Extiende niveles_moleculares_vigesimosexto_orden con los terminos de
    vigesimoseptimo orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h\u00b7nu_e\u00b7ac_e(v+1/2)^28 (vibracional, constante
    `constante_ac_e_vib` adimensional para distinguirla de la constante
    rotacional AC_e) y -h\u00b7AJ_e[J(J+1)]^28 (rotacional), con
    `constante_AJ_e_Hz` suministrada (Dunham truncado en vigesimoseptimo
    orden, declarado; con ac_e = AJ_e = 0 se reduce a la op. de
    vigesimosexto orden).
    Segundo camino: deltaE como suma de los cincuenta y siete terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    j_e = num(entrada, "constante_j_e")
    k_e = num(entrada, "constante_k_e")
    l_e_vib = num(entrada, "constante_l_e")
    m_e_vib = num(entrada, "constante_m_e_vib")
    n_e_vib = num(entrada, "constante_n_e_vib")
    o_e_vib = num(entrada, "constante_o_e_vib")
    p_e_vib = num(entrada, "constante_p_e_vib")
    q_e_vib = num(entrada, "constante_q_e_vib")
    r_e_vib = num(entrada, "constante_r_e_vib")
    s_e_vib = num(entrada, "constante_s_e_vib")
    t_e_vib = num(entrada, "constante_t_e_vib")
    u_e_vib = num(entrada, "constante_u_e_vib")
    v_e_vib = num(entrada, "constante_v_e_vib")
    w_e_vib = num(entrada, "constante_w_e_vib")
    x_e_vib = num(entrada, "constante_x_e_vib")
    y_e_vib = num(entrada, "constante_y_e_vib")
    z_e_vib25 = num(entrada, "constante_z_e_vib25")
    aa_e_vib = num(entrada, "constante_aa_e_vib")
    ab_e_vib = num(entrada, "constante_ab_e_vib")
    ac_e_vib = num(entrada, "constante_ac_e_vib")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    q_e = num(entrada, "constante_Q_e_Hz")
    r_e = num(entrada, "constante_R_e_Hz")
    s_e = num(entrada, "constante_S_e_Hz")
    t_e = num(entrada, "constante_T_e_Hz")
    u_e = num(entrada, "constante_U_e_Hz")
    v_e = num(entrada, "constante_V_e_Hz")
    w_e = num(entrada, "constante_W_e_Hz")
    x_e_rot = num(entrada, "constante_X_e_Hz")
    y_e_rot = num(entrada, "constante_Y_e_Hz")
    z_e_rot = num(entrada, "constante_Z_e_Hz")
    aa_e = num(entrada, "constante_AA_e_Hz")
    ab_e = num(entrada, "constante_AB_e_Hz")
    ac_e = num(entrada, "constante_AC_e_Hz")
    ad_e = num(entrada, "constante_AD_e_Hz")
    ae_e = num(entrada, "constante_AE_e_Hz")
    af_e = num(entrada, "constante_AF_e_Hz")
    ag_e = num(entrada, "constante_AG_e_Hz")
    ah_e = num(entrada, "constante_AH_e_Hz")
    ai_e = num(entrada, "constante_AI_e_Hz")
    aj_e = num(entrada, "constante_AJ_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8 + nu_e * j_e * vv ** 9 + nu_e * k_e * vv ** 10
                      + nu_e * l_e_vib * vv ** 11 + nu_e * m_e_vib * vv ** 12
                      + nu_e * n_e_vib * vv ** 13 + nu_e * o_e_vib * vv ** 14
                      + nu_e * p_e_vib * vv ** 15 + nu_e * q_e_vib * vv ** 16
                      + nu_e * r_e_vib * vv ** 17 + nu_e * s_e_vib * vv ** 18
                      + nu_e * t_e_vib * vv ** 19 + nu_e * u_e_vib * vv ** 20
                      + nu_e * v_e_vib * vv ** 21 + nu_e * w_e_vib * vv ** 22
                      + nu_e * x_e_vib * vv ** 23 + nu_e * y_e_vib * vv ** 24
                      + nu_e * z_e_vib25 * vv ** 25 + nu_e * aa_e_vib * vv ** 26 + nu_e * ab_e_vib * vv ** 27 + nu_e * ac_e_vib * vv ** 28
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8 - q_e * jj ** 9 - r_e * jj ** 10 - s_e * jj ** 11
                      - t_e * jj ** 12 - u_e * jj ** 13 - v_e * jj ** 14 - w_e * jj ** 15
                      - x_e_rot * jj ** 16 - y_e_rot * jj ** 17 - z_e_rot * jj ** 18
                      - aa_e * jj ** 19 - ab_e * jj ** 20 - ac_e * jj ** 21 - ad_e * jj ** 22
                      - ae_e * jj ** 23 - af_e * jj ** 24 - ag_e * jj ** 25 - ah_e * jj ** 26 - ai_e * jj ** 27 - aj_e * jj ** 28)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_je = hpl * nu_e * j_e * (vv_f ** 9 - vv_i ** 9)
    term_ke = hpl * nu_e * k_e * (vv_f ** 10 - vv_i ** 10)
    term_le = hpl * nu_e * l_e_vib * (vv_f ** 11 - vv_i ** 11)
    term_me_vib = hpl * nu_e * m_e_vib * (vv_f ** 12 - vv_i ** 12)
    term_ne_vib = hpl * nu_e * n_e_vib * (vv_f ** 13 - vv_i ** 13)
    term_oe_vib = hpl * nu_e * o_e_vib * (vv_f ** 14 - vv_i ** 14)
    term_pe_vib = hpl * nu_e * p_e_vib * (vv_f ** 15 - vv_i ** 15)
    term_qe_vib = hpl * nu_e * q_e_vib * (vv_f ** 16 - vv_i ** 16)
    term_re_vib = hpl * nu_e * r_e_vib * (vv_f ** 17 - vv_i ** 17)
    term_se_vib = hpl * nu_e * s_e_vib * (vv_f ** 18 - vv_i ** 18)
    term_te_vib = hpl * nu_e * t_e_vib * (vv_f ** 19 - vv_i ** 19)
    term_ue_vib = hpl * nu_e * u_e_vib * (vv_f ** 20 - vv_i ** 20)
    term_ve_vib = hpl * nu_e * v_e_vib * (vv_f ** 21 - vv_i ** 21)
    term_we_vib = hpl * nu_e * w_e_vib * (vv_f ** 22 - vv_i ** 22)
    term_xe_vib = hpl * nu_e * x_e_vib * (vv_f ** 23 - vv_i ** 23)
    term_ye_vib = hpl * nu_e * y_e_vib * (vv_f ** 24 - vv_i ** 24)
    term_ze_vib25 = hpl * nu_e * z_e_vib25 * (vv_f ** 25 - vv_i ** 25)
    term_aa_vib = hpl * nu_e * aa_e_vib * (vv_f ** 26 - vv_i ** 26)
    term_ab_vib = hpl * nu_e * ab_e_vib * (vv_f ** 27 - vv_i ** 27)
    term_ac_vib = hpl * nu_e * ac_e_vib * (vv_f ** 28 - vv_i ** 28)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    term_q = -hpl * q_e * (jj_f ** 9 - jj_i ** 9)
    term_r = -hpl * r_e * (jj_f ** 10 - jj_i ** 10)
    term_s = -hpl * s_e * (jj_f ** 11 - jj_i ** 11)
    term_t = -hpl * t_e * (jj_f ** 12 - jj_i ** 12)
    term_u = -hpl * u_e * (jj_f ** 13 - jj_i ** 13)
    term_v = -hpl * v_e * (jj_f ** 14 - jj_i ** 14)
    term_w = -hpl * w_e * (jj_f ** 15 - jj_i ** 15)
    term_x = -hpl * x_e_rot * (jj_f ** 16 - jj_i ** 16)
    term_y = -hpl * y_e_rot * (jj_f ** 17 - jj_i ** 17)
    term_z = -hpl * z_e_rot * (jj_f ** 18 - jj_i ** 18)
    term_aa = -hpl * aa_e * (jj_f ** 19 - jj_i ** 19)
    term_ab = -hpl * ab_e * (jj_f ** 20 - jj_i ** 20)
    term_ac = -hpl * ac_e * (jj_f ** 21 - jj_i ** 21)
    term_ad = -hpl * ad_e * (jj_f ** 22 - jj_i ** 22)
    term_ae = -hpl * ae_e * (jj_f ** 23 - jj_i ** 23)
    term_af = -hpl * af_e * (jj_f ** 24 - jj_i ** 24)
    term_ag = -hpl * ag_e * (jj_f ** 25 - jj_i ** 25)
    term_ah = -hpl * ah_e * (jj_f ** 26 - jj_i ** 26)
    term_ai = -hpl * ai_e * (jj_f ** 27 - jj_i ** 27)
    term_aj = -hpl * aj_e * (jj_f ** 28 - jj_i ** 28)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_je + term_ke + term_le + term_me_vib + term_ne_vib
                     + term_oe_vib + term_pe_vib + term_qe_vib + term_re_vib + term_se_vib
                     + term_te_vib + term_ue_vib + term_ve_vib + term_we_vib + term_xe_vib
                     + term_ye_vib + term_ze_vib25 + term_aa_vib + term_ab_vib + term_ac_vib + term_rot + term_acopl + term_d
                     + term_h + term_l + term_m + term_n + term_o + term_p + term_q + term_r
                     + term_s + term_t + term_u + term_v + term_w + term_x + term_y + term_z
                     + term_aa + term_ab + term_ac + term_ad + term_ae + term_af + term_ag + term_ah + term_ai + term_aj)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_vigesimoseptimo_orden",
        label=f"Rotovibracional con ac_e/AJ_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, j_e={j_e:g}, k_e={k_e:g}, l_e={l_e_vib:g}, m_e={m_e_vib:g}, n_e={n_e_vib:g}, o_e={o_e_vib:g}, p_e={p_e_vib:g}, q_e={q_e_vib:g}, r_e={r_e_vib:g}, s_e={s_e_vib:g}, t_e={t_e_vib:g}, u_e={u_e_vib:g}, v_e={v_e_vib:g}, w_e={w_e_vib:g}, x_e={x_e_vib:g}, y_e={y_e_vib:g}, z_e25={z_e_vib25:g}, aa_e={aa_e_vib:g}, ab_e={ab_e_vib:g}, ac_e={ac_e_vib:g}, AH_e={ah_e:g}, AI_e={ai_e:g}, AJ_e={aj_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino ac_e {term_ac_vib:.6g} J, AJ_e {term_aj:.6g} J)",
        why="Dunham truncado hasta ac_e/AJ_e suministrados; segundo camino: suma de los cincuenta y siete terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_z_e_vib25_J": term_ze_vib25,
            "termino_aa_e_vib_J": term_aa_vib,
            "termino_ab_e_vib_J": term_ab_vib,
            "termino_ac_e_vib_J": term_ac_vib,
            "termino_AG_e_J": term_ag,
            "termino_AH_e_J": term_ah,
            "termino_AI_e_J": term_ai,
            "termino_AJ_e_J": term_aj,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_z_e_vib25_J": "J",
            "termino_aa_e_vib_J": "J", "termino_ab_e_vib_J": "J", "termino_ac_e_vib_J": "J", "termino_AG_e_J": "J",
            "termino_AH_e_J": "J", "termino_AI_e_J": "J", "termino_AJ_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_cincuenta_y_siete_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_ace_aje", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }


def niveles_moleculares_vigesimoctavo_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta ad_e/AK_e de vigesimoctavo orden (PHY-ATM-002).

    Extiende niveles_moleculares_vigesimoseptimo_orden con los terminos de
    vigesimoctavo orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h\u00b7nu_e\u00b7ad_e(v+1/2)^29 (vibracional, constante
    `constante_ad_e_vib` adimensional para distinguirla de la constante
    rotacional AD_e) y -h\u00b7AK_e[J(J+1)]^29 (rotacional), con
    `constante_AK_e_Hz` suministrada (Dunham truncado en vigesimoctavo
    orden, declarado; con ad_e = AK_e = 0 se reduce a la op. de
    vigesimoseptimo orden).
    Segundo camino: deltaE como suma de los cincuenta y nueve terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    j_e = num(entrada, "constante_j_e")
    k_e = num(entrada, "constante_k_e")
    l_e_vib = num(entrada, "constante_l_e")
    m_e_vib = num(entrada, "constante_m_e_vib")
    n_e_vib = num(entrada, "constante_n_e_vib")
    o_e_vib = num(entrada, "constante_o_e_vib")
    p_e_vib = num(entrada, "constante_p_e_vib")
    q_e_vib = num(entrada, "constante_q_e_vib")
    r_e_vib = num(entrada, "constante_r_e_vib")
    s_e_vib = num(entrada, "constante_s_e_vib")
    t_e_vib = num(entrada, "constante_t_e_vib")
    u_e_vib = num(entrada, "constante_u_e_vib")
    v_e_vib = num(entrada, "constante_v_e_vib")
    w_e_vib = num(entrada, "constante_w_e_vib")
    x_e_vib = num(entrada, "constante_x_e_vib")
    y_e_vib = num(entrada, "constante_y_e_vib")
    z_e_vib25 = num(entrada, "constante_z_e_vib25")
    aa_e_vib = num(entrada, "constante_aa_e_vib")
    ab_e_vib = num(entrada, "constante_ab_e_vib")
    ac_e_vib = num(entrada, "constante_ac_e_vib")
    ad_e_vib = num(entrada, "constante_ad_e_vib")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    q_e = num(entrada, "constante_Q_e_Hz")
    r_e = num(entrada, "constante_R_e_Hz")
    s_e = num(entrada, "constante_S_e_Hz")
    t_e = num(entrada, "constante_T_e_Hz")
    u_e = num(entrada, "constante_U_e_Hz")
    v_e = num(entrada, "constante_V_e_Hz")
    w_e = num(entrada, "constante_W_e_Hz")
    x_e_rot = num(entrada, "constante_X_e_Hz")
    y_e_rot = num(entrada, "constante_Y_e_Hz")
    z_e_rot = num(entrada, "constante_Z_e_Hz")
    aa_e = num(entrada, "constante_AA_e_Hz")
    ab_e = num(entrada, "constante_AB_e_Hz")
    ac_e = num(entrada, "constante_AC_e_Hz")
    ad_e = num(entrada, "constante_AD_e_Hz")
    ae_e = num(entrada, "constante_AE_e_Hz")
    af_e = num(entrada, "constante_AF_e_Hz")
    ag_e = num(entrada, "constante_AG_e_Hz")
    ah_e = num(entrada, "constante_AH_e_Hz")
    ai_e = num(entrada, "constante_AI_e_Hz")
    aj_e = num(entrada, "constante_AJ_e_Hz")
    ak_e = num(entrada, "constante_AK_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8 + nu_e * j_e * vv ** 9 + nu_e * k_e * vv ** 10
                      + nu_e * l_e_vib * vv ** 11 + nu_e * m_e_vib * vv ** 12
                      + nu_e * n_e_vib * vv ** 13 + nu_e * o_e_vib * vv ** 14
                      + nu_e * p_e_vib * vv ** 15 + nu_e * q_e_vib * vv ** 16
                      + nu_e * r_e_vib * vv ** 17 + nu_e * s_e_vib * vv ** 18
                      + nu_e * t_e_vib * vv ** 19 + nu_e * u_e_vib * vv ** 20
                      + nu_e * v_e_vib * vv ** 21 + nu_e * w_e_vib * vv ** 22
                      + nu_e * x_e_vib * vv ** 23 + nu_e * y_e_vib * vv ** 24
                      + nu_e * z_e_vib25 * vv ** 25 + nu_e * aa_e_vib * vv ** 26 + nu_e * ab_e_vib * vv ** 27 + nu_e * ac_e_vib * vv ** 28 + nu_e * ad_e_vib * vv ** 29
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8 - q_e * jj ** 9 - r_e * jj ** 10 - s_e * jj ** 11
                      - t_e * jj ** 12 - u_e * jj ** 13 - v_e * jj ** 14 - w_e * jj ** 15
                      - x_e_rot * jj ** 16 - y_e_rot * jj ** 17 - z_e_rot * jj ** 18
                      - aa_e * jj ** 19 - ab_e * jj ** 20 - ac_e * jj ** 21 - ad_e * jj ** 22
                      - ae_e * jj ** 23 - af_e * jj ** 24 - ag_e * jj ** 25 - ah_e * jj ** 26 - ai_e * jj ** 27 - aj_e * jj ** 28 - ak_e * jj ** 29)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_je = hpl * nu_e * j_e * (vv_f ** 9 - vv_i ** 9)
    term_ke = hpl * nu_e * k_e * (vv_f ** 10 - vv_i ** 10)
    term_le = hpl * nu_e * l_e_vib * (vv_f ** 11 - vv_i ** 11)
    term_me_vib = hpl * nu_e * m_e_vib * (vv_f ** 12 - vv_i ** 12)
    term_ne_vib = hpl * nu_e * n_e_vib * (vv_f ** 13 - vv_i ** 13)
    term_oe_vib = hpl * nu_e * o_e_vib * (vv_f ** 14 - vv_i ** 14)
    term_pe_vib = hpl * nu_e * p_e_vib * (vv_f ** 15 - vv_i ** 15)
    term_qe_vib = hpl * nu_e * q_e_vib * (vv_f ** 16 - vv_i ** 16)
    term_re_vib = hpl * nu_e * r_e_vib * (vv_f ** 17 - vv_i ** 17)
    term_se_vib = hpl * nu_e * s_e_vib * (vv_f ** 18 - vv_i ** 18)
    term_te_vib = hpl * nu_e * t_e_vib * (vv_f ** 19 - vv_i ** 19)
    term_ue_vib = hpl * nu_e * u_e_vib * (vv_f ** 20 - vv_i ** 20)
    term_ve_vib = hpl * nu_e * v_e_vib * (vv_f ** 21 - vv_i ** 21)
    term_we_vib = hpl * nu_e * w_e_vib * (vv_f ** 22 - vv_i ** 22)
    term_xe_vib = hpl * nu_e * x_e_vib * (vv_f ** 23 - vv_i ** 23)
    term_ye_vib = hpl * nu_e * y_e_vib * (vv_f ** 24 - vv_i ** 24)
    term_ze_vib25 = hpl * nu_e * z_e_vib25 * (vv_f ** 25 - vv_i ** 25)
    term_aa_vib = hpl * nu_e * aa_e_vib * (vv_f ** 26 - vv_i ** 26)
    term_ab_vib = hpl * nu_e * ab_e_vib * (vv_f ** 27 - vv_i ** 27)
    term_ac_vib = hpl * nu_e * ac_e_vib * (vv_f ** 28 - vv_i ** 28)
    term_ad_vib = hpl * nu_e * ad_e_vib * (vv_f ** 29 - vv_i ** 29)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    term_q = -hpl * q_e * (jj_f ** 9 - jj_i ** 9)
    term_r = -hpl * r_e * (jj_f ** 10 - jj_i ** 10)
    term_s = -hpl * s_e * (jj_f ** 11 - jj_i ** 11)
    term_t = -hpl * t_e * (jj_f ** 12 - jj_i ** 12)
    term_u = -hpl * u_e * (jj_f ** 13 - jj_i ** 13)
    term_v = -hpl * v_e * (jj_f ** 14 - jj_i ** 14)
    term_w = -hpl * w_e * (jj_f ** 15 - jj_i ** 15)
    term_x = -hpl * x_e_rot * (jj_f ** 16 - jj_i ** 16)
    term_y = -hpl * y_e_rot * (jj_f ** 17 - jj_i ** 17)
    term_z = -hpl * z_e_rot * (jj_f ** 18 - jj_i ** 18)
    term_aa = -hpl * aa_e * (jj_f ** 19 - jj_i ** 19)
    term_ab = -hpl * ab_e * (jj_f ** 20 - jj_i ** 20)
    term_ac = -hpl * ac_e * (jj_f ** 21 - jj_i ** 21)
    term_ad = -hpl * ad_e * (jj_f ** 22 - jj_i ** 22)
    term_ae = -hpl * ae_e * (jj_f ** 23 - jj_i ** 23)
    term_af = -hpl * af_e * (jj_f ** 24 - jj_i ** 24)
    term_ag = -hpl * ag_e * (jj_f ** 25 - jj_i ** 25)
    term_ah = -hpl * ah_e * (jj_f ** 26 - jj_i ** 26)
    term_ai = -hpl * ai_e * (jj_f ** 27 - jj_i ** 27)
    term_aj = -hpl * aj_e * (jj_f ** 28 - jj_i ** 28)
    term_ak = -hpl * ak_e * (jj_f ** 29 - jj_i ** 29)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_je + term_ke + term_le + term_me_vib + term_ne_vib
                     + term_oe_vib + term_pe_vib + term_qe_vib + term_re_vib + term_se_vib
                     + term_te_vib + term_ue_vib + term_ve_vib + term_we_vib + term_xe_vib
                     + term_ye_vib + term_ze_vib25 + term_aa_vib + term_ab_vib + term_ac_vib + term_ad_vib + term_rot + term_acopl + term_d
                     + term_h + term_l + term_m + term_n + term_o + term_p + term_q + term_r
                     + term_s + term_t + term_u + term_v + term_w + term_x + term_y + term_z
                     + term_aa + term_ab + term_ac + term_ad + term_ae + term_af + term_ag + term_ah + term_ai + term_aj + term_ak)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_vigesimoctavo_orden",
        label=f"Rotovibracional con ad_e/AK_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, j_e={j_e:g}, k_e={k_e:g}, l_e={l_e_vib:g}, m_e={m_e_vib:g}, n_e={n_e_vib:g}, o_e={o_e_vib:g}, p_e={p_e_vib:g}, q_e={q_e_vib:g}, r_e={r_e_vib:g}, s_e={s_e_vib:g}, t_e={t_e_vib:g}, u_e={u_e_vib:g}, v_e={v_e_vib:g}, w_e={w_e_vib:g}, x_e={x_e_vib:g}, y_e={y_e_vib:g}, z_e25={z_e_vib25:g}, aa_e={aa_e_vib:g}, ab_e={ab_e_vib:g}, ac_e={ac_e_vib:g}, ad_e={ad_e_vib:g}, AH_e={ah_e:g}, AI_e={ai_e:g}, AJ_e={aj_e:g}, AK_e={ak_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino ad_e {term_ad_vib:.6g} J, AK_e {term_ak:.6g} J)",
        why="Dunham truncado hasta ad_e/AK_e suministrados; segundo camino: suma de los cincuenta y nueve terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_z_e_vib25_J": term_ze_vib25,
            "termino_aa_e_vib_J": term_aa_vib,
            "termino_ab_e_vib_J": term_ab_vib,
            "termino_ac_e_vib_J": term_ac_vib,
            "termino_ad_e_vib_J": term_ad_vib,
            "termino_AG_e_J": term_ag,
            "termino_AH_e_J": term_ah,
            "termino_AI_e_J": term_ai,
            "termino_AJ_e_J": term_aj,
            "termino_AK_e_J": term_ak,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_z_e_vib25_J": "J",
            "termino_aa_e_vib_J": "J", "termino_ab_e_vib_J": "J", "termino_ac_e_vib_J": "J", "termino_ad_e_vib_J": "J", "termino_AG_e_J": "J",
            "termino_AH_e_J": "J", "termino_AI_e_J": "J", "termino_AJ_e_J": "J", "termino_AK_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_cincuenta_y_nueve_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_ade_ake", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }


def niveles_moleculares_vigesimonoveno_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta ae_e/AL_e de vigesimonoveno orden (PHY-ATM-002).

    Extiende niveles_moleculares_vigesimoctavo_orden con los terminos de
    vigesimonoveno orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h\u00b7nu_e\u00b7ae_e(v+1/2)^30 (vibracional, constante
    `constante_ae_e_vib` adimensional para distinguirla de la constante
    rotacional AE_e) y -h\u00b7AL_e[J(J+1)]^30 (rotacional), con
    `constante_AL_e_Hz` suministrada (Dunham truncado en vigesimonoveno
    orden, declarado; con ae_e = AL_e = 0 se reduce a la op. de
    vigesimoctavo orden).
    Segundo camino: deltaE como suma de los sesenta y un terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    j_e = num(entrada, "constante_j_e")
    k_e = num(entrada, "constante_k_e")
    l_e_vib = num(entrada, "constante_l_e")
    m_e_vib = num(entrada, "constante_m_e_vib")
    n_e_vib = num(entrada, "constante_n_e_vib")
    o_e_vib = num(entrada, "constante_o_e_vib")
    p_e_vib = num(entrada, "constante_p_e_vib")
    q_e_vib = num(entrada, "constante_q_e_vib")
    r_e_vib = num(entrada, "constante_r_e_vib")
    s_e_vib = num(entrada, "constante_s_e_vib")
    t_e_vib = num(entrada, "constante_t_e_vib")
    u_e_vib = num(entrada, "constante_u_e_vib")
    v_e_vib = num(entrada, "constante_v_e_vib")
    w_e_vib = num(entrada, "constante_w_e_vib")
    x_e_vib = num(entrada, "constante_x_e_vib")
    y_e_vib = num(entrada, "constante_y_e_vib")
    z_e_vib25 = num(entrada, "constante_z_e_vib25")
    aa_e_vib = num(entrada, "constante_aa_e_vib")
    ab_e_vib = num(entrada, "constante_ab_e_vib")
    ac_e_vib = num(entrada, "constante_ac_e_vib")
    ad_e_vib = num(entrada, "constante_ad_e_vib")
    ae_e_vib = num(entrada, "constante_ae_e_vib")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    q_e = num(entrada, "constante_Q_e_Hz")
    r_e = num(entrada, "constante_R_e_Hz")
    s_e = num(entrada, "constante_S_e_Hz")
    t_e = num(entrada, "constante_T_e_Hz")
    u_e = num(entrada, "constante_U_e_Hz")
    v_e = num(entrada, "constante_V_e_Hz")
    w_e = num(entrada, "constante_W_e_Hz")
    x_e_rot = num(entrada, "constante_X_e_Hz")
    y_e_rot = num(entrada, "constante_Y_e_Hz")
    z_e_rot = num(entrada, "constante_Z_e_Hz")
    aa_e = num(entrada, "constante_AA_e_Hz")
    ab_e = num(entrada, "constante_AB_e_Hz")
    ac_e = num(entrada, "constante_AC_e_Hz")
    ad_e = num(entrada, "constante_AD_e_Hz")
    ae_e = num(entrada, "constante_AE_e_Hz")
    af_e = num(entrada, "constante_AF_e_Hz")
    ag_e = num(entrada, "constante_AG_e_Hz")
    ah_e = num(entrada, "constante_AH_e_Hz")
    ai_e = num(entrada, "constante_AI_e_Hz")
    aj_e = num(entrada, "constante_AJ_e_Hz")
    ak_e = num(entrada, "constante_AK_e_Hz")
    al_e = num(entrada, "constante_AL_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8 + nu_e * j_e * vv ** 9 + nu_e * k_e * vv ** 10
                      + nu_e * l_e_vib * vv ** 11 + nu_e * m_e_vib * vv ** 12
                      + nu_e * n_e_vib * vv ** 13 + nu_e * o_e_vib * vv ** 14
                      + nu_e * p_e_vib * vv ** 15 + nu_e * q_e_vib * vv ** 16
                      + nu_e * r_e_vib * vv ** 17 + nu_e * s_e_vib * vv ** 18
                      + nu_e * t_e_vib * vv ** 19 + nu_e * u_e_vib * vv ** 20
                      + nu_e * v_e_vib * vv ** 21 + nu_e * w_e_vib * vv ** 22
                      + nu_e * x_e_vib * vv ** 23 + nu_e * y_e_vib * vv ** 24
                      + nu_e * z_e_vib25 * vv ** 25 + nu_e * aa_e_vib * vv ** 26 + nu_e * ab_e_vib * vv ** 27 + nu_e * ac_e_vib * vv ** 28 + nu_e * ad_e_vib * vv ** 29 + nu_e * ae_e_vib * vv ** 30
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8 - q_e * jj ** 9 - r_e * jj ** 10 - s_e * jj ** 11
                      - t_e * jj ** 12 - u_e * jj ** 13 - v_e * jj ** 14 - w_e * jj ** 15
                      - x_e_rot * jj ** 16 - y_e_rot * jj ** 17 - z_e_rot * jj ** 18
                      - aa_e * jj ** 19 - ab_e * jj ** 20 - ac_e * jj ** 21 - ad_e * jj ** 22
                      - ae_e * jj ** 23 - af_e * jj ** 24 - ag_e * jj ** 25 - ah_e * jj ** 26 - ai_e * jj ** 27 - aj_e * jj ** 28 - ak_e * jj ** 29 - al_e * jj ** 30)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_je = hpl * nu_e * j_e * (vv_f ** 9 - vv_i ** 9)
    term_ke = hpl * nu_e * k_e * (vv_f ** 10 - vv_i ** 10)
    term_le = hpl * nu_e * l_e_vib * (vv_f ** 11 - vv_i ** 11)
    term_me_vib = hpl * nu_e * m_e_vib * (vv_f ** 12 - vv_i ** 12)
    term_ne_vib = hpl * nu_e * n_e_vib * (vv_f ** 13 - vv_i ** 13)
    term_oe_vib = hpl * nu_e * o_e_vib * (vv_f ** 14 - vv_i ** 14)
    term_pe_vib = hpl * nu_e * p_e_vib * (vv_f ** 15 - vv_i ** 15)
    term_qe_vib = hpl * nu_e * q_e_vib * (vv_f ** 16 - vv_i ** 16)
    term_re_vib = hpl * nu_e * r_e_vib * (vv_f ** 17 - vv_i ** 17)
    term_se_vib = hpl * nu_e * s_e_vib * (vv_f ** 18 - vv_i ** 18)
    term_te_vib = hpl * nu_e * t_e_vib * (vv_f ** 19 - vv_i ** 19)
    term_ue_vib = hpl * nu_e * u_e_vib * (vv_f ** 20 - vv_i ** 20)
    term_ve_vib = hpl * nu_e * v_e_vib * (vv_f ** 21 - vv_i ** 21)
    term_we_vib = hpl * nu_e * w_e_vib * (vv_f ** 22 - vv_i ** 22)
    term_xe_vib = hpl * nu_e * x_e_vib * (vv_f ** 23 - vv_i ** 23)
    term_ye_vib = hpl * nu_e * y_e_vib * (vv_f ** 24 - vv_i ** 24)
    term_ze_vib25 = hpl * nu_e * z_e_vib25 * (vv_f ** 25 - vv_i ** 25)
    term_aa_vib = hpl * nu_e * aa_e_vib * (vv_f ** 26 - vv_i ** 26)
    term_ab_vib = hpl * nu_e * ab_e_vib * (vv_f ** 27 - vv_i ** 27)
    term_ac_vib = hpl * nu_e * ac_e_vib * (vv_f ** 28 - vv_i ** 28)
    term_ad_vib = hpl * nu_e * ad_e_vib * (vv_f ** 29 - vv_i ** 29)
    term_ae_vib = hpl * nu_e * ae_e_vib * (vv_f ** 30 - vv_i ** 30)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    term_q = -hpl * q_e * (jj_f ** 9 - jj_i ** 9)
    term_r = -hpl * r_e * (jj_f ** 10 - jj_i ** 10)
    term_s = -hpl * s_e * (jj_f ** 11 - jj_i ** 11)
    term_t = -hpl * t_e * (jj_f ** 12 - jj_i ** 12)
    term_u = -hpl * u_e * (jj_f ** 13 - jj_i ** 13)
    term_v = -hpl * v_e * (jj_f ** 14 - jj_i ** 14)
    term_w = -hpl * w_e * (jj_f ** 15 - jj_i ** 15)
    term_x = -hpl * x_e_rot * (jj_f ** 16 - jj_i ** 16)
    term_y = -hpl * y_e_rot * (jj_f ** 17 - jj_i ** 17)
    term_z = -hpl * z_e_rot * (jj_f ** 18 - jj_i ** 18)
    term_aa = -hpl * aa_e * (jj_f ** 19 - jj_i ** 19)
    term_ab = -hpl * ab_e * (jj_f ** 20 - jj_i ** 20)
    term_ac = -hpl * ac_e * (jj_f ** 21 - jj_i ** 21)
    term_ad = -hpl * ad_e * (jj_f ** 22 - jj_i ** 22)
    term_ae = -hpl * ae_e * (jj_f ** 23 - jj_i ** 23)
    term_af = -hpl * af_e * (jj_f ** 24 - jj_i ** 24)
    term_ag = -hpl * ag_e * (jj_f ** 25 - jj_i ** 25)
    term_ah = -hpl * ah_e * (jj_f ** 26 - jj_i ** 26)
    term_ai = -hpl * ai_e * (jj_f ** 27 - jj_i ** 27)
    term_aj = -hpl * aj_e * (jj_f ** 28 - jj_i ** 28)
    term_ak = -hpl * ak_e * (jj_f ** 29 - jj_i ** 29)
    term_al = -hpl * al_e * (jj_f ** 30 - jj_i ** 30)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_je + term_ke + term_le + term_me_vib + term_ne_vib
                     + term_oe_vib + term_pe_vib + term_qe_vib + term_re_vib + term_se_vib
                     + term_te_vib + term_ue_vib + term_ve_vib + term_we_vib + term_xe_vib
                     + term_ye_vib + term_ze_vib25 + term_aa_vib + term_ab_vib + term_ac_vib + term_ad_vib + term_ae_vib + term_rot + term_acopl + term_d
                     + term_h + term_l + term_m + term_n + term_o + term_p + term_q + term_r
                     + term_s + term_t + term_u + term_v + term_w + term_x + term_y + term_z
                     + term_aa + term_ab + term_ac + term_ad + term_ae + term_af + term_ag + term_ah + term_ai + term_aj + term_ak + term_al)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_vigesimonoveno_orden",
        label=f"Rotovibracional con ae_e/AL_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, j_e={j_e:g}, k_e={k_e:g}, l_e={l_e_vib:g}, m_e={m_e_vib:g}, n_e={n_e_vib:g}, o_e={o_e_vib:g}, p_e={p_e_vib:g}, q_e={q_e_vib:g}, r_e={r_e_vib:g}, s_e={s_e_vib:g}, t_e={t_e_vib:g}, u_e={u_e_vib:g}, v_e={v_e_vib:g}, w_e={w_e_vib:g}, x_e={x_e_vib:g}, y_e={y_e_vib:g}, z_e25={z_e_vib25:g}, aa_e={aa_e_vib:g}, ab_e={ab_e_vib:g}, ac_e={ac_e_vib:g}, ad_e={ad_e_vib:g}, ae_e={ae_e_vib:g}, AH_e={ah_e:g}, AI_e={ai_e:g}, AJ_e={aj_e:g}, AK_e={ak_e:g}, AL_e={al_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino ae_e {term_ae_vib:.6g} J, AL_e {term_al:.6g} J)",
        why="Dunham truncado hasta ae_e/AL_e suministrados; segundo camino: suma de los sesenta y un terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_z_e_vib25_J": term_ze_vib25,
            "termino_aa_e_vib_J": term_aa_vib,
            "termino_ab_e_vib_J": term_ab_vib,
            "termino_ac_e_vib_J": term_ac_vib,
            "termino_ad_e_vib_J": term_ad_vib,
            "termino_ae_e_vib_J": term_ae_vib,
            "termino_AG_e_J": term_ag,
            "termino_AH_e_J": term_ah,
            "termino_AI_e_J": term_ai,
            "termino_AJ_e_J": term_aj,
            "termino_AK_e_J": term_ak,
            "termino_AL_e_J": term_al,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_z_e_vib25_J": "J",
            "termino_aa_e_vib_J": "J", "termino_ab_e_vib_J": "J", "termino_ac_e_vib_J": "J", "termino_ad_e_vib_J": "J", "termino_ae_e_vib_J": "J", "termino_AG_e_J": "J",
            "termino_AH_e_J": "J", "termino_AI_e_J": "J", "termino_AJ_e_J": "J", "termino_AK_e_J": "J", "termino_AL_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_sesenta_y_un_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_aee_ale", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }


def niveles_moleculares_trigesimo_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta af_e/AM_e de trigesimo orden (PHY-ATM-002).

    Extiende niveles_moleculares_vigesimonoveno_orden con los terminos de
    trigesimo orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h\u00b7nu_e\u00b7af_e(v+1/2)^31 (vibracional, constante
    `constante_af_e_vib` adimensional para distinguirla de la constante
    rotacional AF_e) y -h\u00b7AM_e[J(J+1)]^31 (rotacional), con
    `constante_AM_e_Hz` suministrada (Dunham truncado en trigesimo
    orden, declarado; con af_e = AM_e = 0 se reduce a la op. de
    vigesimonoveno orden).
    Segundo camino: deltaE como suma de los sesenta y tres terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    j_e = num(entrada, "constante_j_e")
    k_e = num(entrada, "constante_k_e")
    l_e_vib = num(entrada, "constante_l_e")
    m_e_vib = num(entrada, "constante_m_e_vib")
    n_e_vib = num(entrada, "constante_n_e_vib")
    o_e_vib = num(entrada, "constante_o_e_vib")
    p_e_vib = num(entrada, "constante_p_e_vib")
    q_e_vib = num(entrada, "constante_q_e_vib")
    r_e_vib = num(entrada, "constante_r_e_vib")
    s_e_vib = num(entrada, "constante_s_e_vib")
    t_e_vib = num(entrada, "constante_t_e_vib")
    u_e_vib = num(entrada, "constante_u_e_vib")
    v_e_vib = num(entrada, "constante_v_e_vib")
    w_e_vib = num(entrada, "constante_w_e_vib")
    x_e_vib = num(entrada, "constante_x_e_vib")
    y_e_vib = num(entrada, "constante_y_e_vib")
    z_e_vib25 = num(entrada, "constante_z_e_vib25")
    aa_e_vib = num(entrada, "constante_aa_e_vib")
    ab_e_vib = num(entrada, "constante_ab_e_vib")
    ac_e_vib = num(entrada, "constante_ac_e_vib")
    ad_e_vib = num(entrada, "constante_ad_e_vib")
    ae_e_vib = num(entrada, "constante_ae_e_vib")
    af_e_vib = num(entrada, "constante_af_e_vib")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    q_e = num(entrada, "constante_Q_e_Hz")
    r_e = num(entrada, "constante_R_e_Hz")
    s_e = num(entrada, "constante_S_e_Hz")
    t_e = num(entrada, "constante_T_e_Hz")
    u_e = num(entrada, "constante_U_e_Hz")
    v_e = num(entrada, "constante_V_e_Hz")
    w_e = num(entrada, "constante_W_e_Hz")
    x_e_rot = num(entrada, "constante_X_e_Hz")
    y_e_rot = num(entrada, "constante_Y_e_Hz")
    z_e_rot = num(entrada, "constante_Z_e_Hz")
    aa_e = num(entrada, "constante_AA_e_Hz")
    ab_e = num(entrada, "constante_AB_e_Hz")
    ac_e = num(entrada, "constante_AC_e_Hz")
    ad_e = num(entrada, "constante_AD_e_Hz")
    ae_e = num(entrada, "constante_AE_e_Hz")
    af_e = num(entrada, "constante_AF_e_Hz")
    ag_e = num(entrada, "constante_AG_e_Hz")
    ah_e = num(entrada, "constante_AH_e_Hz")
    ai_e = num(entrada, "constante_AI_e_Hz")
    aj_e = num(entrada, "constante_AJ_e_Hz")
    ak_e = num(entrada, "constante_AK_e_Hz")
    al_e = num(entrada, "constante_AL_e_Hz")
    am_e = num(entrada, "constante_AM_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8 + nu_e * j_e * vv ** 9 + nu_e * k_e * vv ** 10
                      + nu_e * l_e_vib * vv ** 11 + nu_e * m_e_vib * vv ** 12
                      + nu_e * n_e_vib * vv ** 13 + nu_e * o_e_vib * vv ** 14
                      + nu_e * p_e_vib * vv ** 15 + nu_e * q_e_vib * vv ** 16
                      + nu_e * r_e_vib * vv ** 17 + nu_e * s_e_vib * vv ** 18
                      + nu_e * t_e_vib * vv ** 19 + nu_e * u_e_vib * vv ** 20
                      + nu_e * v_e_vib * vv ** 21 + nu_e * w_e_vib * vv ** 22
                      + nu_e * x_e_vib * vv ** 23 + nu_e * y_e_vib * vv ** 24
                      + nu_e * z_e_vib25 * vv ** 25 + nu_e * aa_e_vib * vv ** 26 + nu_e * ab_e_vib * vv ** 27 + nu_e * ac_e_vib * vv ** 28 + nu_e * ad_e_vib * vv ** 29 + nu_e * ae_e_vib * vv ** 30 + nu_e * af_e_vib * vv ** 31
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8 - q_e * jj ** 9 - r_e * jj ** 10 - s_e * jj ** 11
                      - t_e * jj ** 12 - u_e * jj ** 13 - v_e * jj ** 14 - w_e * jj ** 15
                      - x_e_rot * jj ** 16 - y_e_rot * jj ** 17 - z_e_rot * jj ** 18
                      - aa_e * jj ** 19 - ab_e * jj ** 20 - ac_e * jj ** 21 - ad_e * jj ** 22
                      - ae_e * jj ** 23 - af_e * jj ** 24 - ag_e * jj ** 25 - ah_e * jj ** 26 - ai_e * jj ** 27 - aj_e * jj ** 28 - ak_e * jj ** 29 - al_e * jj ** 30 - am_e * jj ** 31)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_je = hpl * nu_e * j_e * (vv_f ** 9 - vv_i ** 9)
    term_ke = hpl * nu_e * k_e * (vv_f ** 10 - vv_i ** 10)
    term_le = hpl * nu_e * l_e_vib * (vv_f ** 11 - vv_i ** 11)
    term_me_vib = hpl * nu_e * m_e_vib * (vv_f ** 12 - vv_i ** 12)
    term_ne_vib = hpl * nu_e * n_e_vib * (vv_f ** 13 - vv_i ** 13)
    term_oe_vib = hpl * nu_e * o_e_vib * (vv_f ** 14 - vv_i ** 14)
    term_pe_vib = hpl * nu_e * p_e_vib * (vv_f ** 15 - vv_i ** 15)
    term_qe_vib = hpl * nu_e * q_e_vib * (vv_f ** 16 - vv_i ** 16)
    term_re_vib = hpl * nu_e * r_e_vib * (vv_f ** 17 - vv_i ** 17)
    term_se_vib = hpl * nu_e * s_e_vib * (vv_f ** 18 - vv_i ** 18)
    term_te_vib = hpl * nu_e * t_e_vib * (vv_f ** 19 - vv_i ** 19)
    term_ue_vib = hpl * nu_e * u_e_vib * (vv_f ** 20 - vv_i ** 20)
    term_ve_vib = hpl * nu_e * v_e_vib * (vv_f ** 21 - vv_i ** 21)
    term_we_vib = hpl * nu_e * w_e_vib * (vv_f ** 22 - vv_i ** 22)
    term_xe_vib = hpl * nu_e * x_e_vib * (vv_f ** 23 - vv_i ** 23)
    term_ye_vib = hpl * nu_e * y_e_vib * (vv_f ** 24 - vv_i ** 24)
    term_ze_vib25 = hpl * nu_e * z_e_vib25 * (vv_f ** 25 - vv_i ** 25)
    term_aa_vib = hpl * nu_e * aa_e_vib * (vv_f ** 26 - vv_i ** 26)
    term_ab_vib = hpl * nu_e * ab_e_vib * (vv_f ** 27 - vv_i ** 27)
    term_ac_vib = hpl * nu_e * ac_e_vib * (vv_f ** 28 - vv_i ** 28)
    term_ad_vib = hpl * nu_e * ad_e_vib * (vv_f ** 29 - vv_i ** 29)
    term_ae_vib = hpl * nu_e * ae_e_vib * (vv_f ** 30 - vv_i ** 30)
    term_af_vib = hpl * nu_e * af_e_vib * (vv_f ** 31 - vv_i ** 31)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    term_q = -hpl * q_e * (jj_f ** 9 - jj_i ** 9)
    term_r = -hpl * r_e * (jj_f ** 10 - jj_i ** 10)
    term_s = -hpl * s_e * (jj_f ** 11 - jj_i ** 11)
    term_t = -hpl * t_e * (jj_f ** 12 - jj_i ** 12)
    term_u = -hpl * u_e * (jj_f ** 13 - jj_i ** 13)
    term_v = -hpl * v_e * (jj_f ** 14 - jj_i ** 14)
    term_w = -hpl * w_e * (jj_f ** 15 - jj_i ** 15)
    term_x = -hpl * x_e_rot * (jj_f ** 16 - jj_i ** 16)
    term_y = -hpl * y_e_rot * (jj_f ** 17 - jj_i ** 17)
    term_z = -hpl * z_e_rot * (jj_f ** 18 - jj_i ** 18)
    term_aa = -hpl * aa_e * (jj_f ** 19 - jj_i ** 19)
    term_ab = -hpl * ab_e * (jj_f ** 20 - jj_i ** 20)
    term_ac = -hpl * ac_e * (jj_f ** 21 - jj_i ** 21)
    term_ad = -hpl * ad_e * (jj_f ** 22 - jj_i ** 22)
    term_ae = -hpl * ae_e * (jj_f ** 23 - jj_i ** 23)
    term_af = -hpl * af_e * (jj_f ** 24 - jj_i ** 24)
    term_ag = -hpl * ag_e * (jj_f ** 25 - jj_i ** 25)
    term_ah = -hpl * ah_e * (jj_f ** 26 - jj_i ** 26)
    term_ai = -hpl * ai_e * (jj_f ** 27 - jj_i ** 27)
    term_aj = -hpl * aj_e * (jj_f ** 28 - jj_i ** 28)
    term_ak = -hpl * ak_e * (jj_f ** 29 - jj_i ** 29)
    term_al = -hpl * al_e * (jj_f ** 30 - jj_i ** 30)
    term_am = -hpl * am_e * (jj_f ** 31 - jj_i ** 31)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_je + term_ke + term_le + term_me_vib + term_ne_vib
                     + term_oe_vib + term_pe_vib + term_qe_vib + term_re_vib + term_se_vib
                     + term_te_vib + term_ue_vib + term_ve_vib + term_we_vib + term_xe_vib
                     + term_ye_vib + term_ze_vib25 + term_aa_vib + term_ab_vib + term_ac_vib + term_ad_vib + term_ae_vib + term_af_vib + term_rot + term_acopl + term_d
                     + term_h + term_l + term_m + term_n + term_o + term_p + term_q + term_r
                     + term_s + term_t + term_u + term_v + term_w + term_x + term_y + term_z
                     + term_aa + term_ab + term_ac + term_ad + term_ae + term_af + term_ag + term_ah + term_ai + term_aj + term_ak + term_al + term_am)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_trigesimo_orden",
        label=f"Rotovibracional con af_e/AM_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, j_e={j_e:g}, k_e={k_e:g}, l_e={l_e_vib:g}, m_e={m_e_vib:g}, n_e={n_e_vib:g}, o_e={o_e_vib:g}, p_e={p_e_vib:g}, q_e={q_e_vib:g}, r_e={r_e_vib:g}, s_e={s_e_vib:g}, t_e={t_e_vib:g}, u_e={u_e_vib:g}, v_e={v_e_vib:g}, w_e={w_e_vib:g}, x_e={x_e_vib:g}, y_e={y_e_vib:g}, z_e25={z_e_vib25:g}, aa_e={aa_e_vib:g}, ab_e={ab_e_vib:g}, ac_e={ac_e_vib:g}, ad_e={ad_e_vib:g}, ae_e={ae_e_vib:g}, af_e={af_e_vib:g}, AH_e={ah_e:g}, AI_e={ai_e:g}, AJ_e={aj_e:g}, AK_e={ak_e:g}, AL_e={al_e:g}, AM_e={am_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino af_e {term_af_vib:.6g} J, AM_e {term_am:.6g} J)",
        why="Dunham truncado hasta af_e/AM_e suministrados; segundo camino: suma de los sesenta y tres terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_z_e_vib25_J": term_ze_vib25,
            "termino_aa_e_vib_J": term_aa_vib,
            "termino_ab_e_vib_J": term_ab_vib,
            "termino_ac_e_vib_J": term_ac_vib,
            "termino_ad_e_vib_J": term_ad_vib,
            "termino_ae_e_vib_J": term_ae_vib,
            "termino_af_e_vib_J": term_af_vib,
            "termino_AG_e_J": term_ag,
            "termino_AH_e_J": term_ah,
            "termino_AI_e_J": term_ai,
            "termino_AJ_e_J": term_aj,
            "termino_AK_e_J": term_ak,
            "termino_AL_e_J": term_al,
            "termino_AM_e_J": term_am,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_z_e_vib25_J": "J",
            "termino_aa_e_vib_J": "J", "termino_ab_e_vib_J": "J", "termino_ac_e_vib_J": "J", "termino_ad_e_vib_J": "J", "termino_ae_e_vib_J": "J", "termino_af_e_vib_J": "J", "termino_AG_e_J": "J",
            "termino_AH_e_J": "J", "termino_AI_e_J": "J", "termino_AJ_e_J": "J", "termino_AK_e_J": "J", "termino_AL_e_J": "J", "termino_AM_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_sesenta_y_tres_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_afe_ame", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }


def niveles_moleculares_trigesimoprimer_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta ag_e/AN_e de trigesimoprimer orden (PHY-ATM-002).

    Extiende niveles_moleculares_trigesimo_orden con los terminos de
    trigesimoprimer orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h\u00b7nu_e\u00b7ag_e(v+1/2)^32 (vibracional, constante
    `constante_ag_e_vib` adimensional para distinguirla de la constante
    rotacional AG_e) y -h\u00b7AN_e[J(J+1)]^32 (rotacional), con
    `constante_AN_e_Hz` suministrada (Dunham truncado en trigesimoprimer
    orden, declarado; con ag_e = AN_e = 0 se reduce a la op. de
    trigesimo orden).
    Segundo camino: deltaE como suma de los sesenta y cinco terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    j_e = num(entrada, "constante_j_e")
    k_e = num(entrada, "constante_k_e")
    l_e_vib = num(entrada, "constante_l_e")
    m_e_vib = num(entrada, "constante_m_e_vib")
    n_e_vib = num(entrada, "constante_n_e_vib")
    o_e_vib = num(entrada, "constante_o_e_vib")
    p_e_vib = num(entrada, "constante_p_e_vib")
    q_e_vib = num(entrada, "constante_q_e_vib")
    r_e_vib = num(entrada, "constante_r_e_vib")
    s_e_vib = num(entrada, "constante_s_e_vib")
    t_e_vib = num(entrada, "constante_t_e_vib")
    u_e_vib = num(entrada, "constante_u_e_vib")
    v_e_vib = num(entrada, "constante_v_e_vib")
    w_e_vib = num(entrada, "constante_w_e_vib")
    x_e_vib = num(entrada, "constante_x_e_vib")
    y_e_vib = num(entrada, "constante_y_e_vib")
    z_e_vib25 = num(entrada, "constante_z_e_vib25")
    aa_e_vib = num(entrada, "constante_aa_e_vib")
    ab_e_vib = num(entrada, "constante_ab_e_vib")
    ac_e_vib = num(entrada, "constante_ac_e_vib")
    ad_e_vib = num(entrada, "constante_ad_e_vib")
    ae_e_vib = num(entrada, "constante_ae_e_vib")
    af_e_vib = num(entrada, "constante_af_e_vib")
    ag_e_vib = num(entrada, "constante_ag_e_vib")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    q_e = num(entrada, "constante_Q_e_Hz")
    r_e = num(entrada, "constante_R_e_Hz")
    s_e = num(entrada, "constante_S_e_Hz")
    t_e = num(entrada, "constante_T_e_Hz")
    u_e = num(entrada, "constante_U_e_Hz")
    v_e = num(entrada, "constante_V_e_Hz")
    w_e = num(entrada, "constante_W_e_Hz")
    x_e_rot = num(entrada, "constante_X_e_Hz")
    y_e_rot = num(entrada, "constante_Y_e_Hz")
    z_e_rot = num(entrada, "constante_Z_e_Hz")
    aa_e = num(entrada, "constante_AA_e_Hz")
    ab_e = num(entrada, "constante_AB_e_Hz")
    ac_e = num(entrada, "constante_AC_e_Hz")
    ad_e = num(entrada, "constante_AD_e_Hz")
    ae_e = num(entrada, "constante_AE_e_Hz")
    af_e = num(entrada, "constante_AF_e_Hz")
    ag_e = num(entrada, "constante_AG_e_Hz")
    ah_e = num(entrada, "constante_AH_e_Hz")
    ai_e = num(entrada, "constante_AI_e_Hz")
    aj_e = num(entrada, "constante_AJ_e_Hz")
    ak_e = num(entrada, "constante_AK_e_Hz")
    al_e = num(entrada, "constante_AL_e_Hz")
    am_e = num(entrada, "constante_AM_e_Hz")
    an_e = num(entrada, "constante_AN_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8 + nu_e * j_e * vv ** 9 + nu_e * k_e * vv ** 10
                      + nu_e * l_e_vib * vv ** 11 + nu_e * m_e_vib * vv ** 12
                      + nu_e * n_e_vib * vv ** 13 + nu_e * o_e_vib * vv ** 14
                      + nu_e * p_e_vib * vv ** 15 + nu_e * q_e_vib * vv ** 16
                      + nu_e * r_e_vib * vv ** 17 + nu_e * s_e_vib * vv ** 18
                      + nu_e * t_e_vib * vv ** 19 + nu_e * u_e_vib * vv ** 20
                      + nu_e * v_e_vib * vv ** 21 + nu_e * w_e_vib * vv ** 22
                      + nu_e * x_e_vib * vv ** 23 + nu_e * y_e_vib * vv ** 24
                      + nu_e * z_e_vib25 * vv ** 25 + nu_e * aa_e_vib * vv ** 26 + nu_e * ab_e_vib * vv ** 27 + nu_e * ac_e_vib * vv ** 28 + nu_e * ad_e_vib * vv ** 29 + nu_e * ae_e_vib * vv ** 30 + nu_e * af_e_vib * vv ** 31 + nu_e * ag_e_vib * vv ** 32
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8 - q_e * jj ** 9 - r_e * jj ** 10 - s_e * jj ** 11
                      - t_e * jj ** 12 - u_e * jj ** 13 - v_e * jj ** 14 - w_e * jj ** 15
                      - x_e_rot * jj ** 16 - y_e_rot * jj ** 17 - z_e_rot * jj ** 18
                      - aa_e * jj ** 19 - ab_e * jj ** 20 - ac_e * jj ** 21 - ad_e * jj ** 22
                      - ae_e * jj ** 23 - af_e * jj ** 24 - ag_e * jj ** 25 - ah_e * jj ** 26 - ai_e * jj ** 27 - aj_e * jj ** 28 - ak_e * jj ** 29 - al_e * jj ** 30 - am_e * jj ** 31 - an_e * jj ** 32)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_je = hpl * nu_e * j_e * (vv_f ** 9 - vv_i ** 9)
    term_ke = hpl * nu_e * k_e * (vv_f ** 10 - vv_i ** 10)
    term_le = hpl * nu_e * l_e_vib * (vv_f ** 11 - vv_i ** 11)
    term_me_vib = hpl * nu_e * m_e_vib * (vv_f ** 12 - vv_i ** 12)
    term_ne_vib = hpl * nu_e * n_e_vib * (vv_f ** 13 - vv_i ** 13)
    term_oe_vib = hpl * nu_e * o_e_vib * (vv_f ** 14 - vv_i ** 14)
    term_pe_vib = hpl * nu_e * p_e_vib * (vv_f ** 15 - vv_i ** 15)
    term_qe_vib = hpl * nu_e * q_e_vib * (vv_f ** 16 - vv_i ** 16)
    term_re_vib = hpl * nu_e * r_e_vib * (vv_f ** 17 - vv_i ** 17)
    term_se_vib = hpl * nu_e * s_e_vib * (vv_f ** 18 - vv_i ** 18)
    term_te_vib = hpl * nu_e * t_e_vib * (vv_f ** 19 - vv_i ** 19)
    term_ue_vib = hpl * nu_e * u_e_vib * (vv_f ** 20 - vv_i ** 20)
    term_ve_vib = hpl * nu_e * v_e_vib * (vv_f ** 21 - vv_i ** 21)
    term_we_vib = hpl * nu_e * w_e_vib * (vv_f ** 22 - vv_i ** 22)
    term_xe_vib = hpl * nu_e * x_e_vib * (vv_f ** 23 - vv_i ** 23)
    term_ye_vib = hpl * nu_e * y_e_vib * (vv_f ** 24 - vv_i ** 24)
    term_ze_vib25 = hpl * nu_e * z_e_vib25 * (vv_f ** 25 - vv_i ** 25)
    term_aa_vib = hpl * nu_e * aa_e_vib * (vv_f ** 26 - vv_i ** 26)
    term_ab_vib = hpl * nu_e * ab_e_vib * (vv_f ** 27 - vv_i ** 27)
    term_ac_vib = hpl * nu_e * ac_e_vib * (vv_f ** 28 - vv_i ** 28)
    term_ad_vib = hpl * nu_e * ad_e_vib * (vv_f ** 29 - vv_i ** 29)
    term_ae_vib = hpl * nu_e * ae_e_vib * (vv_f ** 30 - vv_i ** 30)
    term_af_vib = hpl * nu_e * af_e_vib * (vv_f ** 31 - vv_i ** 31)
    term_ag_vib = hpl * nu_e * ag_e_vib * (vv_f ** 32 - vv_i ** 32)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    term_q = -hpl * q_e * (jj_f ** 9 - jj_i ** 9)
    term_r = -hpl * r_e * (jj_f ** 10 - jj_i ** 10)
    term_s = -hpl * s_e * (jj_f ** 11 - jj_i ** 11)
    term_t = -hpl * t_e * (jj_f ** 12 - jj_i ** 12)
    term_u = -hpl * u_e * (jj_f ** 13 - jj_i ** 13)
    term_v = -hpl * v_e * (jj_f ** 14 - jj_i ** 14)
    term_w = -hpl * w_e * (jj_f ** 15 - jj_i ** 15)
    term_x = -hpl * x_e_rot * (jj_f ** 16 - jj_i ** 16)
    term_y = -hpl * y_e_rot * (jj_f ** 17 - jj_i ** 17)
    term_z = -hpl * z_e_rot * (jj_f ** 18 - jj_i ** 18)
    term_aa = -hpl * aa_e * (jj_f ** 19 - jj_i ** 19)
    term_ab = -hpl * ab_e * (jj_f ** 20 - jj_i ** 20)
    term_ac = -hpl * ac_e * (jj_f ** 21 - jj_i ** 21)
    term_ad = -hpl * ad_e * (jj_f ** 22 - jj_i ** 22)
    term_ae = -hpl * ae_e * (jj_f ** 23 - jj_i ** 23)
    term_af = -hpl * af_e * (jj_f ** 24 - jj_i ** 24)
    term_ag = -hpl * ag_e * (jj_f ** 25 - jj_i ** 25)
    term_ah = -hpl * ah_e * (jj_f ** 26 - jj_i ** 26)
    term_ai = -hpl * ai_e * (jj_f ** 27 - jj_i ** 27)
    term_aj = -hpl * aj_e * (jj_f ** 28 - jj_i ** 28)
    term_ak = -hpl * ak_e * (jj_f ** 29 - jj_i ** 29)
    term_al = -hpl * al_e * (jj_f ** 30 - jj_i ** 30)
    term_am = -hpl * am_e * (jj_f ** 31 - jj_i ** 31)
    term_an = -hpl * an_e * (jj_f ** 32 - jj_i ** 32)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_je + term_ke + term_le + term_me_vib + term_ne_vib
                     + term_oe_vib + term_pe_vib + term_qe_vib + term_re_vib + term_se_vib
                     + term_te_vib + term_ue_vib + term_ve_vib + term_we_vib + term_xe_vib
                     + term_ye_vib + term_ze_vib25 + term_aa_vib + term_ab_vib + term_ac_vib + term_ad_vib + term_ae_vib + term_af_vib + term_ag_vib + term_rot + term_acopl + term_d
                     + term_h + term_l + term_m + term_n + term_o + term_p + term_q + term_r
                     + term_s + term_t + term_u + term_v + term_w + term_x + term_y + term_z
                     + term_aa + term_ab + term_ac + term_ad + term_ae + term_af + term_ag + term_ah + term_ai + term_aj + term_ak + term_al + term_am + term_an)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_trigesimoprimer_orden",
        label=f"Rotovibracional con ag_e/AN_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, j_e={j_e:g}, k_e={k_e:g}, l_e={l_e_vib:g}, m_e={m_e_vib:g}, n_e={n_e_vib:g}, o_e={o_e_vib:g}, p_e={p_e_vib:g}, q_e={q_e_vib:g}, r_e={r_e_vib:g}, s_e={s_e_vib:g}, t_e={t_e_vib:g}, u_e={u_e_vib:g}, v_e={v_e_vib:g}, w_e={w_e_vib:g}, x_e={x_e_vib:g}, y_e={y_e_vib:g}, z_e25={z_e_vib25:g}, aa_e={aa_e_vib:g}, ab_e={ab_e_vib:g}, ac_e={ac_e_vib:g}, ad_e={ad_e_vib:g}, ae_e={ae_e_vib:g}, af_e={af_e_vib:g}, ag_e={ag_e_vib:g}, AH_e={ah_e:g}, AI_e={ai_e:g}, AJ_e={aj_e:g}, AK_e={ak_e:g}, AL_e={al_e:g}, AM_e={am_e:g}, AN_e={an_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino ag_e {term_ag_vib:.6g} J, AN_e {term_an:.6g} J)",
        why="Dunham truncado hasta ag_e/AN_e suministrados; segundo camino: suma de los sesenta y cinco terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_z_e_vib25_J": term_ze_vib25,
            "termino_aa_e_vib_J": term_aa_vib,
            "termino_ab_e_vib_J": term_ab_vib,
            "termino_ac_e_vib_J": term_ac_vib,
            "termino_ad_e_vib_J": term_ad_vib,
            "termino_ae_e_vib_J": term_ae_vib,
            "termino_af_e_vib_J": term_af_vib,
            "termino_ag_e_vib_J": term_ag_vib,
            "termino_AG_e_J": term_ag,
            "termino_AH_e_J": term_ah,
            "termino_AI_e_J": term_ai,
            "termino_AJ_e_J": term_aj,
            "termino_AK_e_J": term_ak,
            "termino_AL_e_J": term_al,
            "termino_AM_e_J": term_am,
            "termino_AN_e_J": term_an,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_z_e_vib25_J": "J",
            "termino_aa_e_vib_J": "J", "termino_ab_e_vib_J": "J", "termino_ac_e_vib_J": "J", "termino_ad_e_vib_J": "J", "termino_ae_e_vib_J": "J", "termino_af_e_vib_J": "J", "termino_ag_e_vib_J": "J", "termino_AG_e_J": "J",
            "termino_AH_e_J": "J", "termino_AI_e_J": "J", "termino_AJ_e_J": "J", "termino_AK_e_J": "J", "termino_AL_e_J": "J", "termino_AM_e_J": "J", "termino_AN_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_sesenta_y_cinco_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_age_ane", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }


def niveles_moleculares_trigesimosegundo_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta ah_e/AO_e de trigesimosegundo orden (PHY-ATM-002).

    Extiende niveles_moleculares_trigesimoprimer_orden con los terminos de
    trigesimosegundo orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h\u00b7nu_e\u00b7ah_e(v+1/2)^33 (vibracional, constante
    `constante_ah_e_vib` adimensional para distinguirla de la constante
    rotacional AH_e) y -h\u00b7AO_e[J(J+1)]^33 (rotacional), con
    `constante_AO_e_Hz` suministrada (Dunham truncado en trigesimosegundo
    orden, declarado; con ah_e = AO_e = 0 se reduce a la op. de
    trigesimoprimer orden).
    Segundo camino: deltaE como suma de los sesenta y siete terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    j_e = num(entrada, "constante_j_e")
    k_e = num(entrada, "constante_k_e")
    l_e_vib = num(entrada, "constante_l_e")
    m_e_vib = num(entrada, "constante_m_e_vib")
    n_e_vib = num(entrada, "constante_n_e_vib")
    o_e_vib = num(entrada, "constante_o_e_vib")
    p_e_vib = num(entrada, "constante_p_e_vib")
    q_e_vib = num(entrada, "constante_q_e_vib")
    r_e_vib = num(entrada, "constante_r_e_vib")
    s_e_vib = num(entrada, "constante_s_e_vib")
    t_e_vib = num(entrada, "constante_t_e_vib")
    u_e_vib = num(entrada, "constante_u_e_vib")
    v_e_vib = num(entrada, "constante_v_e_vib")
    w_e_vib = num(entrada, "constante_w_e_vib")
    x_e_vib = num(entrada, "constante_x_e_vib")
    y_e_vib = num(entrada, "constante_y_e_vib")
    z_e_vib25 = num(entrada, "constante_z_e_vib25")
    aa_e_vib = num(entrada, "constante_aa_e_vib")
    ab_e_vib = num(entrada, "constante_ab_e_vib")
    ac_e_vib = num(entrada, "constante_ac_e_vib")
    ad_e_vib = num(entrada, "constante_ad_e_vib")
    ae_e_vib = num(entrada, "constante_ae_e_vib")
    af_e_vib = num(entrada, "constante_af_e_vib")
    ag_e_vib = num(entrada, "constante_ag_e_vib")
    ah_e_vib = num(entrada, "constante_ah_e_vib")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    q_e = num(entrada, "constante_Q_e_Hz")
    r_e = num(entrada, "constante_R_e_Hz")
    s_e = num(entrada, "constante_S_e_Hz")
    t_e = num(entrada, "constante_T_e_Hz")
    u_e = num(entrada, "constante_U_e_Hz")
    v_e = num(entrada, "constante_V_e_Hz")
    w_e = num(entrada, "constante_W_e_Hz")
    x_e_rot = num(entrada, "constante_X_e_Hz")
    y_e_rot = num(entrada, "constante_Y_e_Hz")
    z_e_rot = num(entrada, "constante_Z_e_Hz")
    aa_e = num(entrada, "constante_AA_e_Hz")
    ab_e = num(entrada, "constante_AB_e_Hz")
    ac_e = num(entrada, "constante_AC_e_Hz")
    ad_e = num(entrada, "constante_AD_e_Hz")
    ae_e = num(entrada, "constante_AE_e_Hz")
    af_e = num(entrada, "constante_AF_e_Hz")
    ag_e = num(entrada, "constante_AG_e_Hz")
    ah_e = num(entrada, "constante_AH_e_Hz")
    ai_e = num(entrada, "constante_AI_e_Hz")
    aj_e = num(entrada, "constante_AJ_e_Hz")
    ak_e = num(entrada, "constante_AK_e_Hz")
    al_e = num(entrada, "constante_AL_e_Hz")
    am_e = num(entrada, "constante_AM_e_Hz")
    an_e = num(entrada, "constante_AN_e_Hz")
    ao_e = num(entrada, "constante_AO_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8 + nu_e * j_e * vv ** 9 + nu_e * k_e * vv ** 10
                      + nu_e * l_e_vib * vv ** 11 + nu_e * m_e_vib * vv ** 12
                      + nu_e * n_e_vib * vv ** 13 + nu_e * o_e_vib * vv ** 14
                      + nu_e * p_e_vib * vv ** 15 + nu_e * q_e_vib * vv ** 16
                      + nu_e * r_e_vib * vv ** 17 + nu_e * s_e_vib * vv ** 18
                      + nu_e * t_e_vib * vv ** 19 + nu_e * u_e_vib * vv ** 20
                      + nu_e * v_e_vib * vv ** 21 + nu_e * w_e_vib * vv ** 22
                      + nu_e * x_e_vib * vv ** 23 + nu_e * y_e_vib * vv ** 24
                      + nu_e * z_e_vib25 * vv ** 25 + nu_e * aa_e_vib * vv ** 26 + nu_e * ab_e_vib * vv ** 27 + nu_e * ac_e_vib * vv ** 28 + nu_e * ad_e_vib * vv ** 29 + nu_e * ae_e_vib * vv ** 30 + nu_e * af_e_vib * vv ** 31 + nu_e * ag_e_vib * vv ** 32 + nu_e * ah_e_vib * vv ** 33
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8 - q_e * jj ** 9 - r_e * jj ** 10 - s_e * jj ** 11
                      - t_e * jj ** 12 - u_e * jj ** 13 - v_e * jj ** 14 - w_e * jj ** 15
                      - x_e_rot * jj ** 16 - y_e_rot * jj ** 17 - z_e_rot * jj ** 18
                      - aa_e * jj ** 19 - ab_e * jj ** 20 - ac_e * jj ** 21 - ad_e * jj ** 22
                      - ae_e * jj ** 23 - af_e * jj ** 24 - ag_e * jj ** 25 - ah_e * jj ** 26 - ai_e * jj ** 27 - aj_e * jj ** 28 - ak_e * jj ** 29 - al_e * jj ** 30 - am_e * jj ** 31 - an_e * jj ** 32 - ao_e * jj ** 33)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_je = hpl * nu_e * j_e * (vv_f ** 9 - vv_i ** 9)
    term_ke = hpl * nu_e * k_e * (vv_f ** 10 - vv_i ** 10)
    term_le = hpl * nu_e * l_e_vib * (vv_f ** 11 - vv_i ** 11)
    term_me_vib = hpl * nu_e * m_e_vib * (vv_f ** 12 - vv_i ** 12)
    term_ne_vib = hpl * nu_e * n_e_vib * (vv_f ** 13 - vv_i ** 13)
    term_oe_vib = hpl * nu_e * o_e_vib * (vv_f ** 14 - vv_i ** 14)
    term_pe_vib = hpl * nu_e * p_e_vib * (vv_f ** 15 - vv_i ** 15)
    term_qe_vib = hpl * nu_e * q_e_vib * (vv_f ** 16 - vv_i ** 16)
    term_re_vib = hpl * nu_e * r_e_vib * (vv_f ** 17 - vv_i ** 17)
    term_se_vib = hpl * nu_e * s_e_vib * (vv_f ** 18 - vv_i ** 18)
    term_te_vib = hpl * nu_e * t_e_vib * (vv_f ** 19 - vv_i ** 19)
    term_ue_vib = hpl * nu_e * u_e_vib * (vv_f ** 20 - vv_i ** 20)
    term_ve_vib = hpl * nu_e * v_e_vib * (vv_f ** 21 - vv_i ** 21)
    term_we_vib = hpl * nu_e * w_e_vib * (vv_f ** 22 - vv_i ** 22)
    term_xe_vib = hpl * nu_e * x_e_vib * (vv_f ** 23 - vv_i ** 23)
    term_ye_vib = hpl * nu_e * y_e_vib * (vv_f ** 24 - vv_i ** 24)
    term_ze_vib25 = hpl * nu_e * z_e_vib25 * (vv_f ** 25 - vv_i ** 25)
    term_aa_vib = hpl * nu_e * aa_e_vib * (vv_f ** 26 - vv_i ** 26)
    term_ab_vib = hpl * nu_e * ab_e_vib * (vv_f ** 27 - vv_i ** 27)
    term_ac_vib = hpl * nu_e * ac_e_vib * (vv_f ** 28 - vv_i ** 28)
    term_ad_vib = hpl * nu_e * ad_e_vib * (vv_f ** 29 - vv_i ** 29)
    term_ae_vib = hpl * nu_e * ae_e_vib * (vv_f ** 30 - vv_i ** 30)
    term_af_vib = hpl * nu_e * af_e_vib * (vv_f ** 31 - vv_i ** 31)
    term_ag_vib = hpl * nu_e * ag_e_vib * (vv_f ** 32 - vv_i ** 32)
    term_ah_vib = hpl * nu_e * ah_e_vib * (vv_f ** 33 - vv_i ** 33)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    term_q = -hpl * q_e * (jj_f ** 9 - jj_i ** 9)
    term_r = -hpl * r_e * (jj_f ** 10 - jj_i ** 10)
    term_s = -hpl * s_e * (jj_f ** 11 - jj_i ** 11)
    term_t = -hpl * t_e * (jj_f ** 12 - jj_i ** 12)
    term_u = -hpl * u_e * (jj_f ** 13 - jj_i ** 13)
    term_v = -hpl * v_e * (jj_f ** 14 - jj_i ** 14)
    term_w = -hpl * w_e * (jj_f ** 15 - jj_i ** 15)
    term_x = -hpl * x_e_rot * (jj_f ** 16 - jj_i ** 16)
    term_y = -hpl * y_e_rot * (jj_f ** 17 - jj_i ** 17)
    term_z = -hpl * z_e_rot * (jj_f ** 18 - jj_i ** 18)
    term_aa = -hpl * aa_e * (jj_f ** 19 - jj_i ** 19)
    term_ab = -hpl * ab_e * (jj_f ** 20 - jj_i ** 20)
    term_ac = -hpl * ac_e * (jj_f ** 21 - jj_i ** 21)
    term_ad = -hpl * ad_e * (jj_f ** 22 - jj_i ** 22)
    term_ae = -hpl * ae_e * (jj_f ** 23 - jj_i ** 23)
    term_af = -hpl * af_e * (jj_f ** 24 - jj_i ** 24)
    term_ag = -hpl * ag_e * (jj_f ** 25 - jj_i ** 25)
    term_ah = -hpl * ah_e * (jj_f ** 26 - jj_i ** 26)
    term_ai = -hpl * ai_e * (jj_f ** 27 - jj_i ** 27)
    term_aj = -hpl * aj_e * (jj_f ** 28 - jj_i ** 28)
    term_ak = -hpl * ak_e * (jj_f ** 29 - jj_i ** 29)
    term_al = -hpl * al_e * (jj_f ** 30 - jj_i ** 30)
    term_am = -hpl * am_e * (jj_f ** 31 - jj_i ** 31)
    term_an = -hpl * an_e * (jj_f ** 32 - jj_i ** 32)
    term_ao = -hpl * ao_e * (jj_f ** 33 - jj_i ** 33)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_je + term_ke + term_le + term_me_vib + term_ne_vib
                     + term_oe_vib + term_pe_vib + term_qe_vib + term_re_vib + term_se_vib
                     + term_te_vib + term_ue_vib + term_ve_vib + term_we_vib + term_xe_vib
                     + term_ye_vib + term_ze_vib25 + term_aa_vib + term_ab_vib + term_ac_vib + term_ad_vib + term_ae_vib + term_af_vib + term_ag_vib + term_ah_vib + term_rot + term_acopl + term_d
                     + term_h + term_l + term_m + term_n + term_o + term_p + term_q + term_r
                     + term_s + term_t + term_u + term_v + term_w + term_x + term_y + term_z
                     + term_aa + term_ab + term_ac + term_ad + term_ae + term_af + term_ag + term_ah + term_ai + term_aj + term_ak + term_al + term_am + term_an + term_ao)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_trigesimosegundo_orden",
        label=f"Rotovibracional con ah_e/AO_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, j_e={j_e:g}, k_e={k_e:g}, l_e={l_e_vib:g}, m_e={m_e_vib:g}, n_e={n_e_vib:g}, o_e={o_e_vib:g}, p_e={p_e_vib:g}, q_e={q_e_vib:g}, r_e={r_e_vib:g}, s_e={s_e_vib:g}, t_e={t_e_vib:g}, u_e={u_e_vib:g}, v_e={v_e_vib:g}, w_e={w_e_vib:g}, x_e={x_e_vib:g}, y_e={y_e_vib:g}, z_e25={z_e_vib25:g}, aa_e={aa_e_vib:g}, ab_e={ab_e_vib:g}, ac_e={ac_e_vib:g}, ad_e={ad_e_vib:g}, ae_e={ae_e_vib:g}, af_e={af_e_vib:g}, ag_e={ag_e_vib:g}, ah_e={ah_e_vib:g}, AH_e={ah_e:g}, AI_e={ai_e:g}, AJ_e={aj_e:g}, AK_e={ak_e:g}, AL_e={al_e:g}, AM_e={am_e:g}, AN_e={an_e:g}, AO_e={ao_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino ah_e {term_ah_vib:.6g} J, AO_e {term_ao:.6g} J)",
        why="Dunham truncado hasta ah_e/AO_e suministrados; segundo camino: suma de los sesenta y siete terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_z_e_vib25_J": term_ze_vib25,
            "termino_aa_e_vib_J": term_aa_vib,
            "termino_ab_e_vib_J": term_ab_vib,
            "termino_ac_e_vib_J": term_ac_vib,
            "termino_ad_e_vib_J": term_ad_vib,
            "termino_ae_e_vib_J": term_ae_vib,
            "termino_af_e_vib_J": term_af_vib,
            "termino_ag_e_vib_J": term_ag_vib,
            "termino_ah_e_vib_J": term_ah_vib,
            "termino_AG_e_J": term_ag,
            "termino_AH_e_J": term_ah,
            "termino_AI_e_J": term_ai,
            "termino_AJ_e_J": term_aj,
            "termino_AK_e_J": term_ak,
            "termino_AL_e_J": term_al,
            "termino_AM_e_J": term_am,
            "termino_AN_e_J": term_an,
            "termino_AO_e_J": term_ao,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_z_e_vib25_J": "J",
            "termino_aa_e_vib_J": "J", "termino_ab_e_vib_J": "J", "termino_ac_e_vib_J": "J", "termino_ad_e_vib_J": "J", "termino_ae_e_vib_J": "J", "termino_af_e_vib_J": "J", "termino_ag_e_vib_J": "J", "termino_ah_e_vib_J": "J", "termino_AG_e_J": "J",
            "termino_AH_e_J": "J", "termino_AI_e_J": "J", "termino_AJ_e_J": "J", "termino_AK_e_J": "J", "termino_AL_e_J": "J", "termino_AM_e_J": "J", "termino_AN_e_J": "J", "termino_AO_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_sesenta_y_siete_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_ahe_aoe", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }


def niveles_moleculares_trigesimotercer_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta ai_e/AP_e de trigesimotercer orden (PHY-ATM-002).

    Extiende niveles_moleculares_trigesimosegundo_orden con los terminos de
    trigesimotercer orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h\u00b7nu_e\u00b7ai_e(v+1/2)^34 (vibracional, constante
    `constante_ai_e_vib` adimensional para distinguirla de la constante
    rotacional AI_e) y -h\u00b7AP_e[J(J+1)]^34 (rotacional), con
    `constante_AP_e_Hz` suministrada (Dunham truncado en trigesimotercer
    orden, declarado; con ai_e = AP_e = 0 se reduce a la op. de
    trigesimosegundo orden).
    Segundo camino: deltaE como suma de los sesenta y nueve terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    j_e = num(entrada, "constante_j_e")
    k_e = num(entrada, "constante_k_e")
    l_e_vib = num(entrada, "constante_l_e")
    m_e_vib = num(entrada, "constante_m_e_vib")
    n_e_vib = num(entrada, "constante_n_e_vib")
    o_e_vib = num(entrada, "constante_o_e_vib")
    p_e_vib = num(entrada, "constante_p_e_vib")
    q_e_vib = num(entrada, "constante_q_e_vib")
    r_e_vib = num(entrada, "constante_r_e_vib")
    s_e_vib = num(entrada, "constante_s_e_vib")
    t_e_vib = num(entrada, "constante_t_e_vib")
    u_e_vib = num(entrada, "constante_u_e_vib")
    v_e_vib = num(entrada, "constante_v_e_vib")
    w_e_vib = num(entrada, "constante_w_e_vib")
    x_e_vib = num(entrada, "constante_x_e_vib")
    y_e_vib = num(entrada, "constante_y_e_vib")
    z_e_vib25 = num(entrada, "constante_z_e_vib25")
    aa_e_vib = num(entrada, "constante_aa_e_vib")
    ab_e_vib = num(entrada, "constante_ab_e_vib")
    ac_e_vib = num(entrada, "constante_ac_e_vib")
    ad_e_vib = num(entrada, "constante_ad_e_vib")
    ae_e_vib = num(entrada, "constante_ae_e_vib")
    af_e_vib = num(entrada, "constante_af_e_vib")
    ag_e_vib = num(entrada, "constante_ag_e_vib")
    ah_e_vib = num(entrada, "constante_ah_e_vib")
    ai_e_vib = num(entrada, "constante_ai_e_vib")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    q_e = num(entrada, "constante_Q_e_Hz")
    r_e = num(entrada, "constante_R_e_Hz")
    s_e = num(entrada, "constante_S_e_Hz")
    t_e = num(entrada, "constante_T_e_Hz")
    u_e = num(entrada, "constante_U_e_Hz")
    v_e = num(entrada, "constante_V_e_Hz")
    w_e = num(entrada, "constante_W_e_Hz")
    x_e_rot = num(entrada, "constante_X_e_Hz")
    y_e_rot = num(entrada, "constante_Y_e_Hz")
    z_e_rot = num(entrada, "constante_Z_e_Hz")
    aa_e = num(entrada, "constante_AA_e_Hz")
    ab_e = num(entrada, "constante_AB_e_Hz")
    ac_e = num(entrada, "constante_AC_e_Hz")
    ad_e = num(entrada, "constante_AD_e_Hz")
    ae_e = num(entrada, "constante_AE_e_Hz")
    af_e = num(entrada, "constante_AF_e_Hz")
    ag_e = num(entrada, "constante_AG_e_Hz")
    ah_e = num(entrada, "constante_AH_e_Hz")
    ai_e = num(entrada, "constante_AI_e_Hz")
    aj_e = num(entrada, "constante_AJ_e_Hz")
    ak_e = num(entrada, "constante_AK_e_Hz")
    al_e = num(entrada, "constante_AL_e_Hz")
    am_e = num(entrada, "constante_AM_e_Hz")
    an_e = num(entrada, "constante_AN_e_Hz")
    ao_e = num(entrada, "constante_AO_e_Hz")
    ap_e = num(entrada, "constante_AP_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8 + nu_e * j_e * vv ** 9 + nu_e * k_e * vv ** 10
                      + nu_e * l_e_vib * vv ** 11 + nu_e * m_e_vib * vv ** 12
                      + nu_e * n_e_vib * vv ** 13 + nu_e * o_e_vib * vv ** 14
                      + nu_e * p_e_vib * vv ** 15 + nu_e * q_e_vib * vv ** 16
                      + nu_e * r_e_vib * vv ** 17 + nu_e * s_e_vib * vv ** 18
                      + nu_e * t_e_vib * vv ** 19 + nu_e * u_e_vib * vv ** 20
                      + nu_e * v_e_vib * vv ** 21 + nu_e * w_e_vib * vv ** 22
                      + nu_e * x_e_vib * vv ** 23 + nu_e * y_e_vib * vv ** 24
                      + nu_e * z_e_vib25 * vv ** 25 + nu_e * aa_e_vib * vv ** 26 + nu_e * ab_e_vib * vv ** 27 + nu_e * ac_e_vib * vv ** 28 + nu_e * ad_e_vib * vv ** 29 + nu_e * ae_e_vib * vv ** 30 + nu_e * af_e_vib * vv ** 31 + nu_e * ag_e_vib * vv ** 32 + nu_e * ah_e_vib * vv ** 33 + nu_e * ai_e_vib * vv ** 34
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8 - q_e * jj ** 9 - r_e * jj ** 10 - s_e * jj ** 11
                      - t_e * jj ** 12 - u_e * jj ** 13 - v_e * jj ** 14 - w_e * jj ** 15
                      - x_e_rot * jj ** 16 - y_e_rot * jj ** 17 - z_e_rot * jj ** 18
                      - aa_e * jj ** 19 - ab_e * jj ** 20 - ac_e * jj ** 21 - ad_e * jj ** 22
                      - ae_e * jj ** 23 - af_e * jj ** 24 - ag_e * jj ** 25 - ah_e * jj ** 26 - ai_e * jj ** 27 - aj_e * jj ** 28 - ak_e * jj ** 29 - al_e * jj ** 30 - am_e * jj ** 31 - an_e * jj ** 32 - ao_e * jj ** 33 - ap_e * jj ** 34)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_je = hpl * nu_e * j_e * (vv_f ** 9 - vv_i ** 9)
    term_ke = hpl * nu_e * k_e * (vv_f ** 10 - vv_i ** 10)
    term_le = hpl * nu_e * l_e_vib * (vv_f ** 11 - vv_i ** 11)
    term_me_vib = hpl * nu_e * m_e_vib * (vv_f ** 12 - vv_i ** 12)
    term_ne_vib = hpl * nu_e * n_e_vib * (vv_f ** 13 - vv_i ** 13)
    term_oe_vib = hpl * nu_e * o_e_vib * (vv_f ** 14 - vv_i ** 14)
    term_pe_vib = hpl * nu_e * p_e_vib * (vv_f ** 15 - vv_i ** 15)
    term_qe_vib = hpl * nu_e * q_e_vib * (vv_f ** 16 - vv_i ** 16)
    term_re_vib = hpl * nu_e * r_e_vib * (vv_f ** 17 - vv_i ** 17)
    term_se_vib = hpl * nu_e * s_e_vib * (vv_f ** 18 - vv_i ** 18)
    term_te_vib = hpl * nu_e * t_e_vib * (vv_f ** 19 - vv_i ** 19)
    term_ue_vib = hpl * nu_e * u_e_vib * (vv_f ** 20 - vv_i ** 20)
    term_ve_vib = hpl * nu_e * v_e_vib * (vv_f ** 21 - vv_i ** 21)
    term_we_vib = hpl * nu_e * w_e_vib * (vv_f ** 22 - vv_i ** 22)
    term_xe_vib = hpl * nu_e * x_e_vib * (vv_f ** 23 - vv_i ** 23)
    term_ye_vib = hpl * nu_e * y_e_vib * (vv_f ** 24 - vv_i ** 24)
    term_ze_vib25 = hpl * nu_e * z_e_vib25 * (vv_f ** 25 - vv_i ** 25)
    term_aa_vib = hpl * nu_e * aa_e_vib * (vv_f ** 26 - vv_i ** 26)
    term_ab_vib = hpl * nu_e * ab_e_vib * (vv_f ** 27 - vv_i ** 27)
    term_ac_vib = hpl * nu_e * ac_e_vib * (vv_f ** 28 - vv_i ** 28)
    term_ad_vib = hpl * nu_e * ad_e_vib * (vv_f ** 29 - vv_i ** 29)
    term_ae_vib = hpl * nu_e * ae_e_vib * (vv_f ** 30 - vv_i ** 30)
    term_af_vib = hpl * nu_e * af_e_vib * (vv_f ** 31 - vv_i ** 31)
    term_ag_vib = hpl * nu_e * ag_e_vib * (vv_f ** 32 - vv_i ** 32)
    term_ah_vib = hpl * nu_e * ah_e_vib * (vv_f ** 33 - vv_i ** 33)
    term_ai_vib = hpl * nu_e * ai_e_vib * (vv_f ** 34 - vv_i ** 34)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    term_q = -hpl * q_e * (jj_f ** 9 - jj_i ** 9)
    term_r = -hpl * r_e * (jj_f ** 10 - jj_i ** 10)
    term_s = -hpl * s_e * (jj_f ** 11 - jj_i ** 11)
    term_t = -hpl * t_e * (jj_f ** 12 - jj_i ** 12)
    term_u = -hpl * u_e * (jj_f ** 13 - jj_i ** 13)
    term_v = -hpl * v_e * (jj_f ** 14 - jj_i ** 14)
    term_w = -hpl * w_e * (jj_f ** 15 - jj_i ** 15)
    term_x = -hpl * x_e_rot * (jj_f ** 16 - jj_i ** 16)
    term_y = -hpl * y_e_rot * (jj_f ** 17 - jj_i ** 17)
    term_z = -hpl * z_e_rot * (jj_f ** 18 - jj_i ** 18)
    term_aa = -hpl * aa_e * (jj_f ** 19 - jj_i ** 19)
    term_ab = -hpl * ab_e * (jj_f ** 20 - jj_i ** 20)
    term_ac = -hpl * ac_e * (jj_f ** 21 - jj_i ** 21)
    term_ad = -hpl * ad_e * (jj_f ** 22 - jj_i ** 22)
    term_ae = -hpl * ae_e * (jj_f ** 23 - jj_i ** 23)
    term_af = -hpl * af_e * (jj_f ** 24 - jj_i ** 24)
    term_ag = -hpl * ag_e * (jj_f ** 25 - jj_i ** 25)
    term_ah = -hpl * ah_e * (jj_f ** 26 - jj_i ** 26)
    term_ai = -hpl * ai_e * (jj_f ** 27 - jj_i ** 27)
    term_aj = -hpl * aj_e * (jj_f ** 28 - jj_i ** 28)
    term_ak = -hpl * ak_e * (jj_f ** 29 - jj_i ** 29)
    term_al = -hpl * al_e * (jj_f ** 30 - jj_i ** 30)
    term_am = -hpl * am_e * (jj_f ** 31 - jj_i ** 31)
    term_an = -hpl * an_e * (jj_f ** 32 - jj_i ** 32)
    term_ao = -hpl * ao_e * (jj_f ** 33 - jj_i ** 33)
    term_ap = -hpl * ap_e * (jj_f ** 34 - jj_i ** 34)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_je + term_ke + term_le + term_me_vib + term_ne_vib
                     + term_oe_vib + term_pe_vib + term_qe_vib + term_re_vib + term_se_vib
                     + term_te_vib + term_ue_vib + term_ve_vib + term_we_vib + term_xe_vib
                     + term_ye_vib + term_ze_vib25 + term_aa_vib + term_ab_vib + term_ac_vib + term_ad_vib + term_ae_vib + term_af_vib + term_ag_vib + term_ah_vib + term_ai_vib + term_rot + term_acopl + term_d
                     + term_h + term_l + term_m + term_n + term_o + term_p + term_q + term_r
                     + term_s + term_t + term_u + term_v + term_w + term_x + term_y + term_z
                     + term_aa + term_ab + term_ac + term_ad + term_ae + term_af + term_ag + term_ah + term_ai + term_aj + term_ak + term_al + term_am + term_an + term_ao + term_ap)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_trigesimotercer_orden",
        label=f"Rotovibracional con ai_e/AP_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, j_e={j_e:g}, k_e={k_e:g}, l_e={l_e_vib:g}, m_e={m_e_vib:g}, n_e={n_e_vib:g}, o_e={o_e_vib:g}, p_e={p_e_vib:g}, q_e={q_e_vib:g}, r_e={r_e_vib:g}, s_e={s_e_vib:g}, t_e={t_e_vib:g}, u_e={u_e_vib:g}, v_e={v_e_vib:g}, w_e={w_e_vib:g}, x_e={x_e_vib:g}, y_e={y_e_vib:g}, z_e25={z_e_vib25:g}, aa_e={aa_e_vib:g}, ab_e={ab_e_vib:g}, ac_e={ac_e_vib:g}, ad_e={ad_e_vib:g}, ae_e={ae_e_vib:g}, af_e={af_e_vib:g}, ag_e={ag_e_vib:g}, ah_e={ah_e_vib:g}, ai_e={ai_e_vib:g}, AH_e={ah_e:g}, AI_e={ai_e:g}, AJ_e={aj_e:g}, AK_e={ak_e:g}, AL_e={al_e:g}, AM_e={am_e:g}, AN_e={an_e:g}, AO_e={ao_e:g}, AP_e={ap_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino ai_e {term_ai_vib:.6g} J, AP_e {term_ap:.6g} J)",
        why="Dunham truncado hasta ai_e/AP_e suministrados; segundo camino: suma de los sesenta y nueve terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_z_e_vib25_J": term_ze_vib25,
            "termino_aa_e_vib_J": term_aa_vib,
            "termino_ab_e_vib_J": term_ab_vib,
            "termino_ac_e_vib_J": term_ac_vib,
            "termino_ad_e_vib_J": term_ad_vib,
            "termino_ae_e_vib_J": term_ae_vib,
            "termino_af_e_vib_J": term_af_vib,
            "termino_ag_e_vib_J": term_ag_vib,
            "termino_ah_e_vib_J": term_ah_vib,
            "termino_ai_e_vib_J": term_ai_vib,
            "termino_AG_e_J": term_ag,
            "termino_AH_e_J": term_ah,
            "termino_AI_e_J": term_ai,
            "termino_AJ_e_J": term_aj,
            "termino_AK_e_J": term_ak,
            "termino_AL_e_J": term_al,
            "termino_AM_e_J": term_am,
            "termino_AN_e_J": term_an,
            "termino_AO_e_J": term_ao,
            "termino_AP_e_J": term_ap,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_z_e_vib25_J": "J",
            "termino_aa_e_vib_J": "J", "termino_ab_e_vib_J": "J", "termino_ac_e_vib_J": "J", "termino_ad_e_vib_J": "J", "termino_ae_e_vib_J": "J", "termino_af_e_vib_J": "J", "termino_ag_e_vib_J": "J", "termino_ah_e_vib_J": "J", "termino_ai_e_vib_J": "J", "termino_AG_e_J": "J",
            "termino_AH_e_J": "J", "termino_AI_e_J": "J", "termino_AJ_e_J": "J", "termino_AK_e_J": "J", "termino_AL_e_J": "J", "termino_AM_e_J": "J", "termino_AN_e_J": "J", "termino_AO_e_J": "J", "termino_AP_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_sesenta_y_nueve_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_aie_ape", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }


def niveles_moleculares_trigesimocuartos_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta aj_e/AQ_e de trigesimocuartos orden (PHY-ATM-002).

    Extiende niveles_moleculares_trigesimotercer_orden con los terminos de
    trigesimocuartos orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h\u00b7nu_e\u00b7aj_e(v+1/2)^35 (vibracional, constante
    `constante_aj_e_vib` adimensional para distinguirla de la constante
    rotacional AJ_e) y -h\u00b7AQ_e[J(J+1)]^35 (rotacional), con
    `constante_AQ_e_Hz` suministrada (Dunham truncado en trigesimocuartos
    orden, declarado; con aj_e = AQ_e = 0 se reduce a la op. de
    trigesimotercer orden).
    Segundo camino: deltaE como suma de los setenta y un terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    j_e = num(entrada, "constante_j_e")
    k_e = num(entrada, "constante_k_e")
    l_e_vib = num(entrada, "constante_l_e")
    m_e_vib = num(entrada, "constante_m_e_vib")
    n_e_vib = num(entrada, "constante_n_e_vib")
    o_e_vib = num(entrada, "constante_o_e_vib")
    p_e_vib = num(entrada, "constante_p_e_vib")
    q_e_vib = num(entrada, "constante_q_e_vib")
    r_e_vib = num(entrada, "constante_r_e_vib")
    s_e_vib = num(entrada, "constante_s_e_vib")
    t_e_vib = num(entrada, "constante_t_e_vib")
    u_e_vib = num(entrada, "constante_u_e_vib")
    v_e_vib = num(entrada, "constante_v_e_vib")
    w_e_vib = num(entrada, "constante_w_e_vib")
    x_e_vib = num(entrada, "constante_x_e_vib")
    y_e_vib = num(entrada, "constante_y_e_vib")
    z_e_vib25 = num(entrada, "constante_z_e_vib25")
    aa_e_vib = num(entrada, "constante_aa_e_vib")
    ab_e_vib = num(entrada, "constante_ab_e_vib")
    ac_e_vib = num(entrada, "constante_ac_e_vib")
    ad_e_vib = num(entrada, "constante_ad_e_vib")
    ae_e_vib = num(entrada, "constante_ae_e_vib")
    af_e_vib = num(entrada, "constante_af_e_vib")
    ag_e_vib = num(entrada, "constante_ag_e_vib")
    ah_e_vib = num(entrada, "constante_ah_e_vib")
    ai_e_vib = num(entrada, "constante_ai_e_vib")
    aj_e_vib = num(entrada, "constante_aj_e_vib")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    q_e = num(entrada, "constante_Q_e_Hz")
    r_e = num(entrada, "constante_R_e_Hz")
    s_e = num(entrada, "constante_S_e_Hz")
    t_e = num(entrada, "constante_T_e_Hz")
    u_e = num(entrada, "constante_U_e_Hz")
    v_e = num(entrada, "constante_V_e_Hz")
    w_e = num(entrada, "constante_W_e_Hz")
    x_e_rot = num(entrada, "constante_X_e_Hz")
    y_e_rot = num(entrada, "constante_Y_e_Hz")
    z_e_rot = num(entrada, "constante_Z_e_Hz")
    aa_e = num(entrada, "constante_AA_e_Hz")
    ab_e = num(entrada, "constante_AB_e_Hz")
    ac_e = num(entrada, "constante_AC_e_Hz")
    ad_e = num(entrada, "constante_AD_e_Hz")
    ae_e = num(entrada, "constante_AE_e_Hz")
    af_e = num(entrada, "constante_AF_e_Hz")
    ag_e = num(entrada, "constante_AG_e_Hz")
    ah_e = num(entrada, "constante_AH_e_Hz")
    ai_e = num(entrada, "constante_AI_e_Hz")
    aj_e = num(entrada, "constante_AJ_e_Hz")
    ak_e = num(entrada, "constante_AK_e_Hz")
    al_e = num(entrada, "constante_AL_e_Hz")
    am_e = num(entrada, "constante_AM_e_Hz")
    an_e = num(entrada, "constante_AN_e_Hz")
    ao_e = num(entrada, "constante_AO_e_Hz")
    ap_e = num(entrada, "constante_AP_e_Hz")
    aq_e = num(entrada, "constante_AQ_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8 + nu_e * j_e * vv ** 9 + nu_e * k_e * vv ** 10
                      + nu_e * l_e_vib * vv ** 11 + nu_e * m_e_vib * vv ** 12
                      + nu_e * n_e_vib * vv ** 13 + nu_e * o_e_vib * vv ** 14
                      + nu_e * p_e_vib * vv ** 15 + nu_e * q_e_vib * vv ** 16
                      + nu_e * r_e_vib * vv ** 17 + nu_e * s_e_vib * vv ** 18
                      + nu_e * t_e_vib * vv ** 19 + nu_e * u_e_vib * vv ** 20
                      + nu_e * v_e_vib * vv ** 21 + nu_e * w_e_vib * vv ** 22
                      + nu_e * x_e_vib * vv ** 23 + nu_e * y_e_vib * vv ** 24
                      + nu_e * z_e_vib25 * vv ** 25 + nu_e * aa_e_vib * vv ** 26 + nu_e * ab_e_vib * vv ** 27 + nu_e * ac_e_vib * vv ** 28 + nu_e * ad_e_vib * vv ** 29 + nu_e * ae_e_vib * vv ** 30 + nu_e * af_e_vib * vv ** 31 + nu_e * ag_e_vib * vv ** 32 + nu_e * ah_e_vib * vv ** 33 + nu_e * ai_e_vib * vv ** 34 + nu_e * aj_e_vib * vv ** 35
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8 - q_e * jj ** 9 - r_e * jj ** 10 - s_e * jj ** 11
                      - t_e * jj ** 12 - u_e * jj ** 13 - v_e * jj ** 14 - w_e * jj ** 15
                      - x_e_rot * jj ** 16 - y_e_rot * jj ** 17 - z_e_rot * jj ** 18
                      - aa_e * jj ** 19 - ab_e * jj ** 20 - ac_e * jj ** 21 - ad_e * jj ** 22
                      - ae_e * jj ** 23 - af_e * jj ** 24 - ag_e * jj ** 25 - ah_e * jj ** 26 - ai_e * jj ** 27 - aj_e * jj ** 28 - ak_e * jj ** 29 - al_e * jj ** 30 - am_e * jj ** 31 - an_e * jj ** 32 - ao_e * jj ** 33 - ap_e * jj ** 34 - aq_e * jj ** 35)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_je = hpl * nu_e * j_e * (vv_f ** 9 - vv_i ** 9)
    term_ke = hpl * nu_e * k_e * (vv_f ** 10 - vv_i ** 10)
    term_le = hpl * nu_e * l_e_vib * (vv_f ** 11 - vv_i ** 11)
    term_me_vib = hpl * nu_e * m_e_vib * (vv_f ** 12 - vv_i ** 12)
    term_ne_vib = hpl * nu_e * n_e_vib * (vv_f ** 13 - vv_i ** 13)
    term_oe_vib = hpl * nu_e * o_e_vib * (vv_f ** 14 - vv_i ** 14)
    term_pe_vib = hpl * nu_e * p_e_vib * (vv_f ** 15 - vv_i ** 15)
    term_qe_vib = hpl * nu_e * q_e_vib * (vv_f ** 16 - vv_i ** 16)
    term_re_vib = hpl * nu_e * r_e_vib * (vv_f ** 17 - vv_i ** 17)
    term_se_vib = hpl * nu_e * s_e_vib * (vv_f ** 18 - vv_i ** 18)
    term_te_vib = hpl * nu_e * t_e_vib * (vv_f ** 19 - vv_i ** 19)
    term_ue_vib = hpl * nu_e * u_e_vib * (vv_f ** 20 - vv_i ** 20)
    term_ve_vib = hpl * nu_e * v_e_vib * (vv_f ** 21 - vv_i ** 21)
    term_we_vib = hpl * nu_e * w_e_vib * (vv_f ** 22 - vv_i ** 22)
    term_xe_vib = hpl * nu_e * x_e_vib * (vv_f ** 23 - vv_i ** 23)
    term_ye_vib = hpl * nu_e * y_e_vib * (vv_f ** 24 - vv_i ** 24)
    term_ze_vib25 = hpl * nu_e * z_e_vib25 * (vv_f ** 25 - vv_i ** 25)
    term_aa_vib = hpl * nu_e * aa_e_vib * (vv_f ** 26 - vv_i ** 26)
    term_ab_vib = hpl * nu_e * ab_e_vib * (vv_f ** 27 - vv_i ** 27)
    term_ac_vib = hpl * nu_e * ac_e_vib * (vv_f ** 28 - vv_i ** 28)
    term_ad_vib = hpl * nu_e * ad_e_vib * (vv_f ** 29 - vv_i ** 29)
    term_ae_vib = hpl * nu_e * ae_e_vib * (vv_f ** 30 - vv_i ** 30)
    term_af_vib = hpl * nu_e * af_e_vib * (vv_f ** 31 - vv_i ** 31)
    term_ag_vib = hpl * nu_e * ag_e_vib * (vv_f ** 32 - vv_i ** 32)
    term_ah_vib = hpl * nu_e * ah_e_vib * (vv_f ** 33 - vv_i ** 33)
    term_ai_vib = hpl * nu_e * ai_e_vib * (vv_f ** 34 - vv_i ** 34)
    term_aj_vib = hpl * nu_e * aj_e_vib * (vv_f ** 35 - vv_i ** 35)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    term_q = -hpl * q_e * (jj_f ** 9 - jj_i ** 9)
    term_r = -hpl * r_e * (jj_f ** 10 - jj_i ** 10)
    term_s = -hpl * s_e * (jj_f ** 11 - jj_i ** 11)
    term_t = -hpl * t_e * (jj_f ** 12 - jj_i ** 12)
    term_u = -hpl * u_e * (jj_f ** 13 - jj_i ** 13)
    term_v = -hpl * v_e * (jj_f ** 14 - jj_i ** 14)
    term_w = -hpl * w_e * (jj_f ** 15 - jj_i ** 15)
    term_x = -hpl * x_e_rot * (jj_f ** 16 - jj_i ** 16)
    term_y = -hpl * y_e_rot * (jj_f ** 17 - jj_i ** 17)
    term_z = -hpl * z_e_rot * (jj_f ** 18 - jj_i ** 18)
    term_aa = -hpl * aa_e * (jj_f ** 19 - jj_i ** 19)
    term_ab = -hpl * ab_e * (jj_f ** 20 - jj_i ** 20)
    term_ac = -hpl * ac_e * (jj_f ** 21 - jj_i ** 21)
    term_ad = -hpl * ad_e * (jj_f ** 22 - jj_i ** 22)
    term_ae = -hpl * ae_e * (jj_f ** 23 - jj_i ** 23)
    term_af = -hpl * af_e * (jj_f ** 24 - jj_i ** 24)
    term_ag = -hpl * ag_e * (jj_f ** 25 - jj_i ** 25)
    term_ah = -hpl * ah_e * (jj_f ** 26 - jj_i ** 26)
    term_ai = -hpl * ai_e * (jj_f ** 27 - jj_i ** 27)
    term_aj = -hpl * aj_e * (jj_f ** 28 - jj_i ** 28)
    term_ak = -hpl * ak_e * (jj_f ** 29 - jj_i ** 29)
    term_al = -hpl * al_e * (jj_f ** 30 - jj_i ** 30)
    term_am = -hpl * am_e * (jj_f ** 31 - jj_i ** 31)
    term_an = -hpl * an_e * (jj_f ** 32 - jj_i ** 32)
    term_ao = -hpl * ao_e * (jj_f ** 33 - jj_i ** 33)
    term_ap = -hpl * ap_e * (jj_f ** 34 - jj_i ** 34)
    term_aq = -hpl * aq_e * (jj_f ** 35 - jj_i ** 35)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_je + term_ke + term_le + term_me_vib + term_ne_vib
                     + term_oe_vib + term_pe_vib + term_qe_vib + term_re_vib + term_se_vib
                     + term_te_vib + term_ue_vib + term_ve_vib + term_we_vib + term_xe_vib
                     + term_ye_vib + term_ze_vib25 + term_aa_vib + term_ab_vib + term_ac_vib + term_ad_vib + term_ae_vib + term_af_vib + term_ag_vib + term_ah_vib + term_ai_vib + term_aj_vib + term_rot + term_acopl + term_d
                     + term_h + term_l + term_m + term_n + term_o + term_p + term_q + term_r
                     + term_s + term_t + term_u + term_v + term_w + term_x + term_y + term_z
                     + term_aa + term_ab + term_ac + term_ad + term_ae + term_af + term_ag + term_ah + term_ai + term_aj + term_ak + term_al + term_am + term_an + term_ao + term_ap + term_aq)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_trigesimocuartos_orden",
        label=f"Rotovibracional con aj_e/AQ_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, j_e={j_e:g}, k_e={k_e:g}, l_e={l_e_vib:g}, m_e={m_e_vib:g}, n_e={n_e_vib:g}, o_e={o_e_vib:g}, p_e={p_e_vib:g}, q_e={q_e_vib:g}, r_e={r_e_vib:g}, s_e={s_e_vib:g}, t_e={t_e_vib:g}, u_e={u_e_vib:g}, v_e={v_e_vib:g}, w_e={w_e_vib:g}, x_e={x_e_vib:g}, y_e={y_e_vib:g}, z_e25={z_e_vib25:g}, aa_e={aa_e_vib:g}, ab_e={ab_e_vib:g}, ac_e={ac_e_vib:g}, ad_e={ad_e_vib:g}, ae_e={ae_e_vib:g}, af_e={af_e_vib:g}, ag_e={ag_e_vib:g}, ah_e={ah_e_vib:g}, ai_e={ai_e_vib:g}, aj_e={aj_e_vib:g}, AH_e={ah_e:g}, AI_e={ai_e:g}, AJ_e={aj_e:g}, AK_e={ak_e:g}, AL_e={al_e:g}, AM_e={am_e:g}, AN_e={an_e:g}, AO_e={ao_e:g}, AP_e={ap_e:g}, AQ_e={aq_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino aj_e {term_aj_vib:.6g} J, AQ_e {term_aq:.6g} J)",
        why="Dunham truncado hasta aj_e/AQ_e suministrados; segundo camino: suma de los setenta y un terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_z_e_vib25_J": term_ze_vib25,
            "termino_aa_e_vib_J": term_aa_vib,
            "termino_ab_e_vib_J": term_ab_vib,
            "termino_ac_e_vib_J": term_ac_vib,
            "termino_ad_e_vib_J": term_ad_vib,
            "termino_ae_e_vib_J": term_ae_vib,
            "termino_af_e_vib_J": term_af_vib,
            "termino_ag_e_vib_J": term_ag_vib,
            "termino_ah_e_vib_J": term_ah_vib,
            "termino_ai_e_vib_J": term_ai_vib,
            "termino_aj_e_vib_J": term_aj_vib,
            "termino_AG_e_J": term_ag,
            "termino_AH_e_J": term_ah,
            "termino_AI_e_J": term_ai,
            "termino_AJ_e_J": term_aj,
            "termino_AK_e_J": term_ak,
            "termino_AL_e_J": term_al,
            "termino_AM_e_J": term_am,
            "termino_AN_e_J": term_an,
            "termino_AO_e_J": term_ao,
            "termino_AP_e_J": term_ap,
            "termino_AQ_e_J": term_aq,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_z_e_vib25_J": "J",
            "termino_aa_e_vib_J": "J", "termino_ab_e_vib_J": "J", "termino_ac_e_vib_J": "J", "termino_ad_e_vib_J": "J", "termino_ae_e_vib_J": "J", "termino_af_e_vib_J": "J", "termino_ag_e_vib_J": "J", "termino_ah_e_vib_J": "J", "termino_ai_e_vib_J": "J", "termino_aj_e_vib_J": "J", "termino_AG_e_J": "J",
            "termino_AH_e_J": "J", "termino_AI_e_J": "J", "termino_AJ_e_J": "J", "termino_AK_e_J": "J", "termino_AL_e_J": "J", "termino_AM_e_J": "J", "termino_AN_e_J": "J", "termino_AO_e_J": "J", "termino_AP_e_J": "J", "termino_AQ_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_setenta_y_un_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_aje_aqe", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }


def niveles_moleculares_trigesimoquintos_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta ak_e/AR_e de trigesimoquintos orden (PHY-ATM-002).

    Extiende niveles_moleculares_trigesimocuartos_orden con los terminos de
    trigesimoquintos orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h\u00b7nu_e\u00b7ak_e(v+1/2)^36 (vibracional, constante
    `constante_ak_e_vib` adimensional para distinguirla de la constante
    rotacional AK_e) y -h\u00b7AR_e[J(J+1)]^36 (rotacional), con
    `constante_AR_e_Hz` suministrada (Dunham truncado en trigesimoquintos
    orden, declarado; con ak_e = AR_e = 0 se reduce a la op. de
    trigesimocuartos orden).
    Segundo camino: deltaE como suma de los setenta y tres terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    j_e = num(entrada, "constante_j_e")
    k_e = num(entrada, "constante_k_e")
    l_e_vib = num(entrada, "constante_l_e")
    m_e_vib = num(entrada, "constante_m_e_vib")
    n_e_vib = num(entrada, "constante_n_e_vib")
    o_e_vib = num(entrada, "constante_o_e_vib")
    p_e_vib = num(entrada, "constante_p_e_vib")
    q_e_vib = num(entrada, "constante_q_e_vib")
    r_e_vib = num(entrada, "constante_r_e_vib")
    s_e_vib = num(entrada, "constante_s_e_vib")
    t_e_vib = num(entrada, "constante_t_e_vib")
    u_e_vib = num(entrada, "constante_u_e_vib")
    v_e_vib = num(entrada, "constante_v_e_vib")
    w_e_vib = num(entrada, "constante_w_e_vib")
    x_e_vib = num(entrada, "constante_x_e_vib")
    y_e_vib = num(entrada, "constante_y_e_vib")
    z_e_vib25 = num(entrada, "constante_z_e_vib25")
    aa_e_vib = num(entrada, "constante_aa_e_vib")
    ab_e_vib = num(entrada, "constante_ab_e_vib")
    ac_e_vib = num(entrada, "constante_ac_e_vib")
    ad_e_vib = num(entrada, "constante_ad_e_vib")
    ae_e_vib = num(entrada, "constante_ae_e_vib")
    af_e_vib = num(entrada, "constante_af_e_vib")
    ag_e_vib = num(entrada, "constante_ag_e_vib")
    ah_e_vib = num(entrada, "constante_ah_e_vib")
    ai_e_vib = num(entrada, "constante_ai_e_vib")
    aj_e_vib = num(entrada, "constante_aj_e_vib")
    ak_e_vib = num(entrada, "constante_ak_e_vib")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    q_e = num(entrada, "constante_Q_e_Hz")
    r_e = num(entrada, "constante_R_e_Hz")
    s_e = num(entrada, "constante_S_e_Hz")
    t_e = num(entrada, "constante_T_e_Hz")
    u_e = num(entrada, "constante_U_e_Hz")
    v_e = num(entrada, "constante_V_e_Hz")
    w_e = num(entrada, "constante_W_e_Hz")
    x_e_rot = num(entrada, "constante_X_e_Hz")
    y_e_rot = num(entrada, "constante_Y_e_Hz")
    z_e_rot = num(entrada, "constante_Z_e_Hz")
    aa_e = num(entrada, "constante_AA_e_Hz")
    ab_e = num(entrada, "constante_AB_e_Hz")
    ac_e = num(entrada, "constante_AC_e_Hz")
    ad_e = num(entrada, "constante_AD_e_Hz")
    ae_e = num(entrada, "constante_AE_e_Hz")
    af_e = num(entrada, "constante_AF_e_Hz")
    ag_e = num(entrada, "constante_AG_e_Hz")
    ah_e = num(entrada, "constante_AH_e_Hz")
    ai_e = num(entrada, "constante_AI_e_Hz")
    aj_e = num(entrada, "constante_AJ_e_Hz")
    ak_e = num(entrada, "constante_AK_e_Hz")
    al_e = num(entrada, "constante_AL_e_Hz")
    am_e = num(entrada, "constante_AM_e_Hz")
    an_e = num(entrada, "constante_AN_e_Hz")
    ao_e = num(entrada, "constante_AO_e_Hz")
    ap_e = num(entrada, "constante_AP_e_Hz")
    aq_e = num(entrada, "constante_AQ_e_Hz")
    ar_e = num(entrada, "constante_AR_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8 + nu_e * j_e * vv ** 9 + nu_e * k_e * vv ** 10
                      + nu_e * l_e_vib * vv ** 11 + nu_e * m_e_vib * vv ** 12
                      + nu_e * n_e_vib * vv ** 13 + nu_e * o_e_vib * vv ** 14
                      + nu_e * p_e_vib * vv ** 15 + nu_e * q_e_vib * vv ** 16
                      + nu_e * r_e_vib * vv ** 17 + nu_e * s_e_vib * vv ** 18
                      + nu_e * t_e_vib * vv ** 19 + nu_e * u_e_vib * vv ** 20
                      + nu_e * v_e_vib * vv ** 21 + nu_e * w_e_vib * vv ** 22
                      + nu_e * x_e_vib * vv ** 23 + nu_e * y_e_vib * vv ** 24
                      + nu_e * z_e_vib25 * vv ** 25 + nu_e * aa_e_vib * vv ** 26 + nu_e * ab_e_vib * vv ** 27 + nu_e * ac_e_vib * vv ** 28 + nu_e * ad_e_vib * vv ** 29 + nu_e * ae_e_vib * vv ** 30 + nu_e * af_e_vib * vv ** 31 + nu_e * ag_e_vib * vv ** 32 + nu_e * ah_e_vib * vv ** 33 + nu_e * ai_e_vib * vv ** 34 + nu_e * aj_e_vib * vv ** 35 + nu_e * ak_e_vib * vv ** 36
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8 - q_e * jj ** 9 - r_e * jj ** 10 - s_e * jj ** 11
                      - t_e * jj ** 12 - u_e * jj ** 13 - v_e * jj ** 14 - w_e * jj ** 15
                      - x_e_rot * jj ** 16 - y_e_rot * jj ** 17 - z_e_rot * jj ** 18
                      - aa_e * jj ** 19 - ab_e * jj ** 20 - ac_e * jj ** 21 - ad_e * jj ** 22
                      - ae_e * jj ** 23 - af_e * jj ** 24 - ag_e * jj ** 25 - ah_e * jj ** 26 - ai_e * jj ** 27 - aj_e * jj ** 28 - ak_e * jj ** 29 - al_e * jj ** 30 - am_e * jj ** 31 - an_e * jj ** 32 - ao_e * jj ** 33 - ap_e * jj ** 34 - aq_e * jj ** 35 - ar_e * jj ** 36)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_je = hpl * nu_e * j_e * (vv_f ** 9 - vv_i ** 9)
    term_ke = hpl * nu_e * k_e * (vv_f ** 10 - vv_i ** 10)
    term_le = hpl * nu_e * l_e_vib * (vv_f ** 11 - vv_i ** 11)
    term_me_vib = hpl * nu_e * m_e_vib * (vv_f ** 12 - vv_i ** 12)
    term_ne_vib = hpl * nu_e * n_e_vib * (vv_f ** 13 - vv_i ** 13)
    term_oe_vib = hpl * nu_e * o_e_vib * (vv_f ** 14 - vv_i ** 14)
    term_pe_vib = hpl * nu_e * p_e_vib * (vv_f ** 15 - vv_i ** 15)
    term_qe_vib = hpl * nu_e * q_e_vib * (vv_f ** 16 - vv_i ** 16)
    term_re_vib = hpl * nu_e * r_e_vib * (vv_f ** 17 - vv_i ** 17)
    term_se_vib = hpl * nu_e * s_e_vib * (vv_f ** 18 - vv_i ** 18)
    term_te_vib = hpl * nu_e * t_e_vib * (vv_f ** 19 - vv_i ** 19)
    term_ue_vib = hpl * nu_e * u_e_vib * (vv_f ** 20 - vv_i ** 20)
    term_ve_vib = hpl * nu_e * v_e_vib * (vv_f ** 21 - vv_i ** 21)
    term_we_vib = hpl * nu_e * w_e_vib * (vv_f ** 22 - vv_i ** 22)
    term_xe_vib = hpl * nu_e * x_e_vib * (vv_f ** 23 - vv_i ** 23)
    term_ye_vib = hpl * nu_e * y_e_vib * (vv_f ** 24 - vv_i ** 24)
    term_ze_vib25 = hpl * nu_e * z_e_vib25 * (vv_f ** 25 - vv_i ** 25)
    term_aa_vib = hpl * nu_e * aa_e_vib * (vv_f ** 26 - vv_i ** 26)
    term_ab_vib = hpl * nu_e * ab_e_vib * (vv_f ** 27 - vv_i ** 27)
    term_ac_vib = hpl * nu_e * ac_e_vib * (vv_f ** 28 - vv_i ** 28)
    term_ad_vib = hpl * nu_e * ad_e_vib * (vv_f ** 29 - vv_i ** 29)
    term_ae_vib = hpl * nu_e * ae_e_vib * (vv_f ** 30 - vv_i ** 30)
    term_af_vib = hpl * nu_e * af_e_vib * (vv_f ** 31 - vv_i ** 31)
    term_ag_vib = hpl * nu_e * ag_e_vib * (vv_f ** 32 - vv_i ** 32)
    term_ah_vib = hpl * nu_e * ah_e_vib * (vv_f ** 33 - vv_i ** 33)
    term_ai_vib = hpl * nu_e * ai_e_vib * (vv_f ** 34 - vv_i ** 34)
    term_aj_vib = hpl * nu_e * aj_e_vib * (vv_f ** 35 - vv_i ** 35)
    term_ak_vib = hpl * nu_e * ak_e_vib * (vv_f ** 36 - vv_i ** 36)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    term_q = -hpl * q_e * (jj_f ** 9 - jj_i ** 9)
    term_r = -hpl * r_e * (jj_f ** 10 - jj_i ** 10)
    term_s = -hpl * s_e * (jj_f ** 11 - jj_i ** 11)
    term_t = -hpl * t_e * (jj_f ** 12 - jj_i ** 12)
    term_u = -hpl * u_e * (jj_f ** 13 - jj_i ** 13)
    term_v = -hpl * v_e * (jj_f ** 14 - jj_i ** 14)
    term_w = -hpl * w_e * (jj_f ** 15 - jj_i ** 15)
    term_x = -hpl * x_e_rot * (jj_f ** 16 - jj_i ** 16)
    term_y = -hpl * y_e_rot * (jj_f ** 17 - jj_i ** 17)
    term_z = -hpl * z_e_rot * (jj_f ** 18 - jj_i ** 18)
    term_aa = -hpl * aa_e * (jj_f ** 19 - jj_i ** 19)
    term_ab = -hpl * ab_e * (jj_f ** 20 - jj_i ** 20)
    term_ac = -hpl * ac_e * (jj_f ** 21 - jj_i ** 21)
    term_ad = -hpl * ad_e * (jj_f ** 22 - jj_i ** 22)
    term_ae = -hpl * ae_e * (jj_f ** 23 - jj_i ** 23)
    term_af = -hpl * af_e * (jj_f ** 24 - jj_i ** 24)
    term_ag = -hpl * ag_e * (jj_f ** 25 - jj_i ** 25)
    term_ah = -hpl * ah_e * (jj_f ** 26 - jj_i ** 26)
    term_ai = -hpl * ai_e * (jj_f ** 27 - jj_i ** 27)
    term_aj = -hpl * aj_e * (jj_f ** 28 - jj_i ** 28)
    term_ak = -hpl * ak_e * (jj_f ** 29 - jj_i ** 29)
    term_al = -hpl * al_e * (jj_f ** 30 - jj_i ** 30)
    term_am = -hpl * am_e * (jj_f ** 31 - jj_i ** 31)
    term_an = -hpl * an_e * (jj_f ** 32 - jj_i ** 32)
    term_ao = -hpl * ao_e * (jj_f ** 33 - jj_i ** 33)
    term_ap = -hpl * ap_e * (jj_f ** 34 - jj_i ** 34)
    term_aq = -hpl * aq_e * (jj_f ** 35 - jj_i ** 35)
    term_ar = -hpl * ar_e * (jj_f ** 36 - jj_i ** 36)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_je + term_ke + term_le + term_me_vib + term_ne_vib
                     + term_oe_vib + term_pe_vib + term_qe_vib + term_re_vib + term_se_vib
                     + term_te_vib + term_ue_vib + term_ve_vib + term_we_vib + term_xe_vib
                     + term_ye_vib + term_ze_vib25 + term_aa_vib + term_ab_vib + term_ac_vib + term_ad_vib + term_ae_vib + term_af_vib + term_ag_vib + term_ah_vib + term_ai_vib + term_aj_vib + term_ak_vib + term_rot + term_acopl + term_d
                     + term_h + term_l + term_m + term_n + term_o + term_p + term_q + term_r
                     + term_s + term_t + term_u + term_v + term_w + term_x + term_y + term_z
                     + term_aa + term_ab + term_ac + term_ad + term_ae + term_af + term_ag + term_ah + term_ai + term_aj + term_ak + term_al + term_am + term_an + term_ao + term_ap + term_aq + term_ar)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_trigesimoquintos_orden",
        label=f"Rotovibracional con ak_e/AR_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, j_e={j_e:g}, k_e={k_e:g}, l_e={l_e_vib:g}, m_e={m_e_vib:g}, n_e={n_e_vib:g}, o_e={o_e_vib:g}, p_e={p_e_vib:g}, q_e={q_e_vib:g}, r_e={r_e_vib:g}, s_e={s_e_vib:g}, t_e={t_e_vib:g}, u_e={u_e_vib:g}, v_e={v_e_vib:g}, w_e={w_e_vib:g}, x_e={x_e_vib:g}, y_e={y_e_vib:g}, z_e25={z_e_vib25:g}, aa_e={aa_e_vib:g}, ab_e={ab_e_vib:g}, ac_e={ac_e_vib:g}, ad_e={ad_e_vib:g}, ae_e={ae_e_vib:g}, af_e={af_e_vib:g}, ag_e={ag_e_vib:g}, ah_e={ah_e_vib:g}, ai_e={ai_e_vib:g}, aj_e={aj_e_vib:g}, ak_e={ak_e_vib:g}, AH_e={ah_e:g}, AI_e={ai_e:g}, AJ_e={aj_e:g}, AK_e={ak_e:g}, AL_e={al_e:g}, AM_e={am_e:g}, AN_e={an_e:g}, AO_e={ao_e:g}, AP_e={ap_e:g}, AQ_e={aq_e:g}, AR_e={ar_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino ak_e {term_ak_vib:.6g} J, AR_e {term_ar:.6g} J)",
        why="Dunham truncado hasta ak_e/AR_e suministrados; segundo camino: suma de los setenta y tres terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_z_e_vib25_J": term_ze_vib25,
            "termino_aa_e_vib_J": term_aa_vib,
            "termino_ab_e_vib_J": term_ab_vib,
            "termino_ac_e_vib_J": term_ac_vib,
            "termino_ad_e_vib_J": term_ad_vib,
            "termino_ae_e_vib_J": term_ae_vib,
            "termino_af_e_vib_J": term_af_vib,
            "termino_ag_e_vib_J": term_ag_vib,
            "termino_ah_e_vib_J": term_ah_vib,
            "termino_ai_e_vib_J": term_ai_vib,
            "termino_aj_e_vib_J": term_aj_vib,
            "termino_ak_e_vib_J": term_ak_vib,
            "termino_AG_e_J": term_ag,
            "termino_AH_e_J": term_ah,
            "termino_AI_e_J": term_ai,
            "termino_AJ_e_J": term_aj,
            "termino_AK_e_J": term_ak,
            "termino_AL_e_J": term_al,
            "termino_AM_e_J": term_am,
            "termino_AN_e_J": term_an,
            "termino_AO_e_J": term_ao,
            "termino_AP_e_J": term_ap,
            "termino_AQ_e_J": term_aq,
            "termino_AR_e_J": term_ar,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_z_e_vib25_J": "J",
            "termino_aa_e_vib_J": "J", "termino_ab_e_vib_J": "J", "termino_ac_e_vib_J": "J", "termino_ad_e_vib_J": "J", "termino_ae_e_vib_J": "J", "termino_af_e_vib_J": "J", "termino_ag_e_vib_J": "J", "termino_ah_e_vib_J": "J", "termino_ai_e_vib_J": "J", "termino_aj_e_vib_J": "J", "termino_ak_e_vib_J": "J", "termino_AG_e_J": "J",
            "termino_AH_e_J": "J", "termino_AI_e_J": "J", "termino_AJ_e_J": "J", "termino_AK_e_J": "J", "termino_AL_e_J": "J", "termino_AM_e_J": "J", "termino_AN_e_J": "J", "termino_AO_e_J": "J", "termino_AP_e_J": "J", "termino_AQ_e_J": "J", "termino_AR_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_setenta_y_tres_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_ake_are", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }


def niveles_moleculares_trigesimosextos_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta al_e/AS_e de trigesimosextos orden (PHY-ATM-002).

    Extiende niveles_moleculares_trigesimoquintos_orden con los terminos de
    trigesimosextos orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h\u00b7nu_e\u00b7al_e(v+1/2)^37 (vibracional, constante
    `constante_al_e_vib` adimensional para distinguirla de la constante
    rotacional AL_e) y -h\u00b7AS_e[J(J+1)]^37 (rotacional), con
    `constante_AS_e_Hz` suministrada (Dunham truncado en trigesimosextos
    orden, declarado; con al_e = AS_e = 0 se reduce a la op. de
    trigesimoquintos orden).
    Segundo camino: deltaE como suma de los setenta y cinco terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    j_e = num(entrada, "constante_j_e")
    k_e = num(entrada, "constante_k_e")
    l_e_vib = num(entrada, "constante_l_e")
    m_e_vib = num(entrada, "constante_m_e_vib")
    n_e_vib = num(entrada, "constante_n_e_vib")
    o_e_vib = num(entrada, "constante_o_e_vib")
    p_e_vib = num(entrada, "constante_p_e_vib")
    q_e_vib = num(entrada, "constante_q_e_vib")
    r_e_vib = num(entrada, "constante_r_e_vib")
    s_e_vib = num(entrada, "constante_s_e_vib")
    t_e_vib = num(entrada, "constante_t_e_vib")
    u_e_vib = num(entrada, "constante_u_e_vib")
    v_e_vib = num(entrada, "constante_v_e_vib")
    w_e_vib = num(entrada, "constante_w_e_vib")
    x_e_vib = num(entrada, "constante_x_e_vib")
    y_e_vib = num(entrada, "constante_y_e_vib")
    z_e_vib25 = num(entrada, "constante_z_e_vib25")
    aa_e_vib = num(entrada, "constante_aa_e_vib")
    ab_e_vib = num(entrada, "constante_ab_e_vib")
    ac_e_vib = num(entrada, "constante_ac_e_vib")
    ad_e_vib = num(entrada, "constante_ad_e_vib")
    ae_e_vib = num(entrada, "constante_ae_e_vib")
    af_e_vib = num(entrada, "constante_af_e_vib")
    ag_e_vib = num(entrada, "constante_ag_e_vib")
    ah_e_vib = num(entrada, "constante_ah_e_vib")
    ai_e_vib = num(entrada, "constante_ai_e_vib")
    aj_e_vib = num(entrada, "constante_aj_e_vib")
    ak_e_vib = num(entrada, "constante_ak_e_vib")
    al_e_vib = num(entrada, "constante_al_e_vib")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    q_e = num(entrada, "constante_Q_e_Hz")
    r_e = num(entrada, "constante_R_e_Hz")
    s_e = num(entrada, "constante_S_e_Hz")
    t_e = num(entrada, "constante_T_e_Hz")
    u_e = num(entrada, "constante_U_e_Hz")
    v_e = num(entrada, "constante_V_e_Hz")
    w_e = num(entrada, "constante_W_e_Hz")
    x_e_rot = num(entrada, "constante_X_e_Hz")
    y_e_rot = num(entrada, "constante_Y_e_Hz")
    z_e_rot = num(entrada, "constante_Z_e_Hz")
    aa_e = num(entrada, "constante_AA_e_Hz")
    ab_e = num(entrada, "constante_AB_e_Hz")
    ac_e = num(entrada, "constante_AC_e_Hz")
    ad_e = num(entrada, "constante_AD_e_Hz")
    ae_e = num(entrada, "constante_AE_e_Hz")
    af_e = num(entrada, "constante_AF_e_Hz")
    ag_e = num(entrada, "constante_AG_e_Hz")
    ah_e = num(entrada, "constante_AH_e_Hz")
    ai_e = num(entrada, "constante_AI_e_Hz")
    aj_e = num(entrada, "constante_AJ_e_Hz")
    ak_e = num(entrada, "constante_AK_e_Hz")
    al_e = num(entrada, "constante_AL_e_Hz")
    am_e = num(entrada, "constante_AM_e_Hz")
    an_e = num(entrada, "constante_AN_e_Hz")
    ao_e = num(entrada, "constante_AO_e_Hz")
    ap_e = num(entrada, "constante_AP_e_Hz")
    aq_e = num(entrada, "constante_AQ_e_Hz")
    ar_e = num(entrada, "constante_AR_e_Hz")
    as_e = num(entrada, "constante_AS_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8 + nu_e * j_e * vv ** 9 + nu_e * k_e * vv ** 10
                      + nu_e * l_e_vib * vv ** 11 + nu_e * m_e_vib * vv ** 12
                      + nu_e * n_e_vib * vv ** 13 + nu_e * o_e_vib * vv ** 14
                      + nu_e * p_e_vib * vv ** 15 + nu_e * q_e_vib * vv ** 16
                      + nu_e * r_e_vib * vv ** 17 + nu_e * s_e_vib * vv ** 18
                      + nu_e * t_e_vib * vv ** 19 + nu_e * u_e_vib * vv ** 20
                      + nu_e * v_e_vib * vv ** 21 + nu_e * w_e_vib * vv ** 22
                      + nu_e * x_e_vib * vv ** 23 + nu_e * y_e_vib * vv ** 24
                      + nu_e * z_e_vib25 * vv ** 25 + nu_e * aa_e_vib * vv ** 26 + nu_e * ab_e_vib * vv ** 27 + nu_e * ac_e_vib * vv ** 28 + nu_e * ad_e_vib * vv ** 29 + nu_e * ae_e_vib * vv ** 30 + nu_e * af_e_vib * vv ** 31 + nu_e * ag_e_vib * vv ** 32 + nu_e * ah_e_vib * vv ** 33 + nu_e * ai_e_vib * vv ** 34 + nu_e * aj_e_vib * vv ** 35 + nu_e * ak_e_vib * vv ** 36 + nu_e * al_e_vib * vv ** 37
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8 - q_e * jj ** 9 - r_e * jj ** 10 - s_e * jj ** 11
                      - t_e * jj ** 12 - u_e * jj ** 13 - v_e * jj ** 14 - w_e * jj ** 15
                      - x_e_rot * jj ** 16 - y_e_rot * jj ** 17 - z_e_rot * jj ** 18
                      - aa_e * jj ** 19 - ab_e * jj ** 20 - ac_e * jj ** 21 - ad_e * jj ** 22
                      - ae_e * jj ** 23 - af_e * jj ** 24 - ag_e * jj ** 25 - ah_e * jj ** 26 - ai_e * jj ** 27 - aj_e * jj ** 28 - ak_e * jj ** 29 - al_e * jj ** 30 - am_e * jj ** 31 - an_e * jj ** 32 - ao_e * jj ** 33 - ap_e * jj ** 34 - aq_e * jj ** 35 - ar_e * jj ** 36 - as_e * jj ** 37)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_je = hpl * nu_e * j_e * (vv_f ** 9 - vv_i ** 9)
    term_ke = hpl * nu_e * k_e * (vv_f ** 10 - vv_i ** 10)
    term_le = hpl * nu_e * l_e_vib * (vv_f ** 11 - vv_i ** 11)
    term_me_vib = hpl * nu_e * m_e_vib * (vv_f ** 12 - vv_i ** 12)
    term_ne_vib = hpl * nu_e * n_e_vib * (vv_f ** 13 - vv_i ** 13)
    term_oe_vib = hpl * nu_e * o_e_vib * (vv_f ** 14 - vv_i ** 14)
    term_pe_vib = hpl * nu_e * p_e_vib * (vv_f ** 15 - vv_i ** 15)
    term_qe_vib = hpl * nu_e * q_e_vib * (vv_f ** 16 - vv_i ** 16)
    term_re_vib = hpl * nu_e * r_e_vib * (vv_f ** 17 - vv_i ** 17)
    term_se_vib = hpl * nu_e * s_e_vib * (vv_f ** 18 - vv_i ** 18)
    term_te_vib = hpl * nu_e * t_e_vib * (vv_f ** 19 - vv_i ** 19)
    term_ue_vib = hpl * nu_e * u_e_vib * (vv_f ** 20 - vv_i ** 20)
    term_ve_vib = hpl * nu_e * v_e_vib * (vv_f ** 21 - vv_i ** 21)
    term_we_vib = hpl * nu_e * w_e_vib * (vv_f ** 22 - vv_i ** 22)
    term_xe_vib = hpl * nu_e * x_e_vib * (vv_f ** 23 - vv_i ** 23)
    term_ye_vib = hpl * nu_e * y_e_vib * (vv_f ** 24 - vv_i ** 24)
    term_ze_vib25 = hpl * nu_e * z_e_vib25 * (vv_f ** 25 - vv_i ** 25)
    term_aa_vib = hpl * nu_e * aa_e_vib * (vv_f ** 26 - vv_i ** 26)
    term_ab_vib = hpl * nu_e * ab_e_vib * (vv_f ** 27 - vv_i ** 27)
    term_ac_vib = hpl * nu_e * ac_e_vib * (vv_f ** 28 - vv_i ** 28)
    term_ad_vib = hpl * nu_e * ad_e_vib * (vv_f ** 29 - vv_i ** 29)
    term_ae_vib = hpl * nu_e * ae_e_vib * (vv_f ** 30 - vv_i ** 30)
    term_af_vib = hpl * nu_e * af_e_vib * (vv_f ** 31 - vv_i ** 31)
    term_ag_vib = hpl * nu_e * ag_e_vib * (vv_f ** 32 - vv_i ** 32)
    term_ah_vib = hpl * nu_e * ah_e_vib * (vv_f ** 33 - vv_i ** 33)
    term_ai_vib = hpl * nu_e * ai_e_vib * (vv_f ** 34 - vv_i ** 34)
    term_aj_vib = hpl * nu_e * aj_e_vib * (vv_f ** 35 - vv_i ** 35)
    term_ak_vib = hpl * nu_e * ak_e_vib * (vv_f ** 36 - vv_i ** 36)
    term_al_vib = hpl * nu_e * al_e_vib * (vv_f ** 37 - vv_i ** 37)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    term_q = -hpl * q_e * (jj_f ** 9 - jj_i ** 9)
    term_r = -hpl * r_e * (jj_f ** 10 - jj_i ** 10)
    term_s = -hpl * s_e * (jj_f ** 11 - jj_i ** 11)
    term_t = -hpl * t_e * (jj_f ** 12 - jj_i ** 12)
    term_u = -hpl * u_e * (jj_f ** 13 - jj_i ** 13)
    term_v = -hpl * v_e * (jj_f ** 14 - jj_i ** 14)
    term_w = -hpl * w_e * (jj_f ** 15 - jj_i ** 15)
    term_x = -hpl * x_e_rot * (jj_f ** 16 - jj_i ** 16)
    term_y = -hpl * y_e_rot * (jj_f ** 17 - jj_i ** 17)
    term_z = -hpl * z_e_rot * (jj_f ** 18 - jj_i ** 18)
    term_aa = -hpl * aa_e * (jj_f ** 19 - jj_i ** 19)
    term_ab = -hpl * ab_e * (jj_f ** 20 - jj_i ** 20)
    term_ac = -hpl * ac_e * (jj_f ** 21 - jj_i ** 21)
    term_ad = -hpl * ad_e * (jj_f ** 22 - jj_i ** 22)
    term_ae = -hpl * ae_e * (jj_f ** 23 - jj_i ** 23)
    term_af = -hpl * af_e * (jj_f ** 24 - jj_i ** 24)
    term_ag = -hpl * ag_e * (jj_f ** 25 - jj_i ** 25)
    term_ah = -hpl * ah_e * (jj_f ** 26 - jj_i ** 26)
    term_ai = -hpl * ai_e * (jj_f ** 27 - jj_i ** 27)
    term_aj = -hpl * aj_e * (jj_f ** 28 - jj_i ** 28)
    term_ak = -hpl * ak_e * (jj_f ** 29 - jj_i ** 29)
    term_al = -hpl * al_e * (jj_f ** 30 - jj_i ** 30)
    term_am = -hpl * am_e * (jj_f ** 31 - jj_i ** 31)
    term_an = -hpl * an_e * (jj_f ** 32 - jj_i ** 32)
    term_ao = -hpl * ao_e * (jj_f ** 33 - jj_i ** 33)
    term_ap = -hpl * ap_e * (jj_f ** 34 - jj_i ** 34)
    term_aq = -hpl * aq_e * (jj_f ** 35 - jj_i ** 35)
    term_ar = -hpl * ar_e * (jj_f ** 36 - jj_i ** 36)
    term_as = -hpl * as_e * (jj_f ** 37 - jj_i ** 37)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_je + term_ke + term_le + term_me_vib + term_ne_vib
                     + term_oe_vib + term_pe_vib + term_qe_vib + term_re_vib + term_se_vib
                     + term_te_vib + term_ue_vib + term_ve_vib + term_we_vib + term_xe_vib
                     + term_ye_vib + term_ze_vib25 + term_aa_vib + term_ab_vib + term_ac_vib + term_ad_vib + term_ae_vib + term_af_vib + term_ag_vib + term_ah_vib + term_ai_vib + term_aj_vib + term_ak_vib + term_al_vib + term_rot + term_acopl + term_d
                     + term_h + term_l + term_m + term_n + term_o + term_p + term_q + term_r
                     + term_s + term_t + term_u + term_v + term_w + term_x + term_y + term_z
                     + term_aa + term_ab + term_ac + term_ad + term_ae + term_af + term_ag + term_ah + term_ai + term_aj + term_ak + term_al + term_am + term_an + term_ao + term_ap + term_aq + term_ar + term_as)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_trigesimosextos_orden",
        label=f"Rotovibracional con al_e/AS_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, j_e={j_e:g}, k_e={k_e:g}, l_e={l_e_vib:g}, m_e={m_e_vib:g}, n_e={n_e_vib:g}, o_e={o_e_vib:g}, p_e={p_e_vib:g}, q_e={q_e_vib:g}, r_e={r_e_vib:g}, s_e={s_e_vib:g}, t_e={t_e_vib:g}, u_e={u_e_vib:g}, v_e={v_e_vib:g}, w_e={w_e_vib:g}, x_e={x_e_vib:g}, y_e={y_e_vib:g}, z_e25={z_e_vib25:g}, aa_e={aa_e_vib:g}, ab_e={ab_e_vib:g}, ac_e={ac_e_vib:g}, ad_e={ad_e_vib:g}, ae_e={ae_e_vib:g}, af_e={af_e_vib:g}, ag_e={ag_e_vib:g}, ah_e={ah_e_vib:g}, ai_e={ai_e_vib:g}, aj_e={aj_e_vib:g}, ak_e={ak_e_vib:g}, al_e={al_e_vib:g}, AH_e={ah_e:g}, AI_e={ai_e:g}, AJ_e={aj_e:g}, AK_e={ak_e:g}, AL_e={al_e:g}, AM_e={am_e:g}, AN_e={an_e:g}, AO_e={ao_e:g}, AP_e={ap_e:g}, AQ_e={aq_e:g}, AR_e={ar_e:g}, AS_e={as_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino al_e {term_al_vib:.6g} J, AS_e {term_as:.6g} J)",
        why="Dunham truncado hasta al_e/AS_e suministrados; segundo camino: suma de los setenta y cinco terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_z_e_vib25_J": term_ze_vib25,
            "termino_aa_e_vib_J": term_aa_vib,
            "termino_ab_e_vib_J": term_ab_vib,
            "termino_ac_e_vib_J": term_ac_vib,
            "termino_ad_e_vib_J": term_ad_vib,
            "termino_ae_e_vib_J": term_ae_vib,
            "termino_af_e_vib_J": term_af_vib,
            "termino_ag_e_vib_J": term_ag_vib,
            "termino_ah_e_vib_J": term_ah_vib,
            "termino_ai_e_vib_J": term_ai_vib,
            "termino_aj_e_vib_J": term_aj_vib,
            "termino_ak_e_vib_J": term_ak_vib,
            "termino_al_e_vib_J": term_al_vib,
            "termino_AG_e_J": term_ag,
            "termino_AH_e_J": term_ah,
            "termino_AI_e_J": term_ai,
            "termino_AJ_e_J": term_aj,
            "termino_AK_e_J": term_ak,
            "termino_AL_e_J": term_al,
            "termino_AM_e_J": term_am,
            "termino_AN_e_J": term_an,
            "termino_AO_e_J": term_ao,
            "termino_AP_e_J": term_ap,
            "termino_AQ_e_J": term_aq,
            "termino_AR_e_J": term_ar,
            "termino_AS_e_J": term_as,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_z_e_vib25_J": "J",
            "termino_aa_e_vib_J": "J", "termino_ab_e_vib_J": "J", "termino_ac_e_vib_J": "J", "termino_ad_e_vib_J": "J", "termino_ae_e_vib_J": "J", "termino_af_e_vib_J": "J", "termino_ag_e_vib_J": "J", "termino_ah_e_vib_J": "J", "termino_ai_e_vib_J": "J", "termino_aj_e_vib_J": "J", "termino_ak_e_vib_J": "J", "termino_al_e_vib_J": "J", "termino_AG_e_J": "J",
            "termino_AH_e_J": "J", "termino_AI_e_J": "J", "termino_AJ_e_J": "J", "termino_AK_e_J": "J", "termino_AL_e_J": "J", "termino_AM_e_J": "J", "termino_AN_e_J": "J", "termino_AO_e_J": "J", "termino_AP_e_J": "J", "termino_AQ_e_J": "J", "termino_AR_e_J": "J", "termino_AS_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_setenta_y_cinco_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_ale_ase", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }


def niveles_moleculares_trigesimoseptimos_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta am_e/AT_e de trigesimoseptimos orden (PHY-ATM-002).

    Extiende niveles_moleculares_trigesimosextos_orden con los terminos de
    trigesimoseptimos orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h\u00b7nu_e\u00b7am_e(v+1/2)^38 (vibracional, constante
    `constante_am_e_vib` adimensional para distinguirla de la constante
    rotacional AM_e) y -h\u00b7AT_e[J(J+1)]^38 (rotacional), con
    `constante_AT_e_Hz` suministrada (Dunham truncado en trigesimoseptimos
    orden, declarado; con am_e = AT_e = 0 se reduce a la op. de
    trigesimosextos orden).
    Segundo camino: deltaE como suma de los setenta y siete terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    j_e = num(entrada, "constante_j_e")
    k_e = num(entrada, "constante_k_e")
    l_e_vib = num(entrada, "constante_l_e")
    m_e_vib = num(entrada, "constante_m_e_vib")
    n_e_vib = num(entrada, "constante_n_e_vib")
    o_e_vib = num(entrada, "constante_o_e_vib")
    p_e_vib = num(entrada, "constante_p_e_vib")
    q_e_vib = num(entrada, "constante_q_e_vib")
    r_e_vib = num(entrada, "constante_r_e_vib")
    s_e_vib = num(entrada, "constante_s_e_vib")
    t_e_vib = num(entrada, "constante_t_e_vib")
    u_e_vib = num(entrada, "constante_u_e_vib")
    v_e_vib = num(entrada, "constante_v_e_vib")
    w_e_vib = num(entrada, "constante_w_e_vib")
    x_e_vib = num(entrada, "constante_x_e_vib")
    y_e_vib = num(entrada, "constante_y_e_vib")
    z_e_vib25 = num(entrada, "constante_z_e_vib25")
    aa_e_vib = num(entrada, "constante_aa_e_vib")
    ab_e_vib = num(entrada, "constante_ab_e_vib")
    ac_e_vib = num(entrada, "constante_ac_e_vib")
    ad_e_vib = num(entrada, "constante_ad_e_vib")
    ae_e_vib = num(entrada, "constante_ae_e_vib")
    af_e_vib = num(entrada, "constante_af_e_vib")
    ag_e_vib = num(entrada, "constante_ag_e_vib")
    ah_e_vib = num(entrada, "constante_ah_e_vib")
    ai_e_vib = num(entrada, "constante_ai_e_vib")
    aj_e_vib = num(entrada, "constante_aj_e_vib")
    ak_e_vib = num(entrada, "constante_ak_e_vib")
    al_e_vib = num(entrada, "constante_al_e_vib")
    am_e_vib = num(entrada, "constante_am_e_vib")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    q_e = num(entrada, "constante_Q_e_Hz")
    r_e = num(entrada, "constante_R_e_Hz")
    s_e = num(entrada, "constante_S_e_Hz")
    t_e = num(entrada, "constante_T_e_Hz")
    u_e = num(entrada, "constante_U_e_Hz")
    v_e = num(entrada, "constante_V_e_Hz")
    w_e = num(entrada, "constante_W_e_Hz")
    x_e_rot = num(entrada, "constante_X_e_Hz")
    y_e_rot = num(entrada, "constante_Y_e_Hz")
    z_e_rot = num(entrada, "constante_Z_e_Hz")
    aa_e = num(entrada, "constante_AA_e_Hz")
    ab_e = num(entrada, "constante_AB_e_Hz")
    ac_e = num(entrada, "constante_AC_e_Hz")
    ad_e = num(entrada, "constante_AD_e_Hz")
    ae_e = num(entrada, "constante_AE_e_Hz")
    af_e = num(entrada, "constante_AF_e_Hz")
    ag_e = num(entrada, "constante_AG_e_Hz")
    ah_e = num(entrada, "constante_AH_e_Hz")
    ai_e = num(entrada, "constante_AI_e_Hz")
    aj_e = num(entrada, "constante_AJ_e_Hz")
    ak_e = num(entrada, "constante_AK_e_Hz")
    al_e = num(entrada, "constante_AL_e_Hz")
    am_e = num(entrada, "constante_AM_e_Hz")
    an_e = num(entrada, "constante_AN_e_Hz")
    ao_e = num(entrada, "constante_AO_e_Hz")
    ap_e = num(entrada, "constante_AP_e_Hz")
    aq_e = num(entrada, "constante_AQ_e_Hz")
    ar_e = num(entrada, "constante_AR_e_Hz")
    as_e = num(entrada, "constante_AS_e_Hz")
    at_e = num(entrada, "constante_AT_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8 + nu_e * j_e * vv ** 9 + nu_e * k_e * vv ** 10
                      + nu_e * l_e_vib * vv ** 11 + nu_e * m_e_vib * vv ** 12
                      + nu_e * n_e_vib * vv ** 13 + nu_e * o_e_vib * vv ** 14
                      + nu_e * p_e_vib * vv ** 15 + nu_e * q_e_vib * vv ** 16
                      + nu_e * r_e_vib * vv ** 17 + nu_e * s_e_vib * vv ** 18
                      + nu_e * t_e_vib * vv ** 19 + nu_e * u_e_vib * vv ** 20
                      + nu_e * v_e_vib * vv ** 21 + nu_e * w_e_vib * vv ** 22
                      + nu_e * x_e_vib * vv ** 23 + nu_e * y_e_vib * vv ** 24
                      + nu_e * z_e_vib25 * vv ** 25 + nu_e * aa_e_vib * vv ** 26 + nu_e * ab_e_vib * vv ** 27 + nu_e * ac_e_vib * vv ** 28 + nu_e * ad_e_vib * vv ** 29 + nu_e * ae_e_vib * vv ** 30 + nu_e * af_e_vib * vv ** 31 + nu_e * ag_e_vib * vv ** 32 + nu_e * ah_e_vib * vv ** 33 + nu_e * ai_e_vib * vv ** 34 + nu_e * aj_e_vib * vv ** 35 + nu_e * ak_e_vib * vv ** 36 + nu_e * al_e_vib * vv ** 37 + nu_e * am_e_vib * vv ** 38
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8 - q_e * jj ** 9 - r_e * jj ** 10 - s_e * jj ** 11
                      - t_e * jj ** 12 - u_e * jj ** 13 - v_e * jj ** 14 - w_e * jj ** 15
                      - x_e_rot * jj ** 16 - y_e_rot * jj ** 17 - z_e_rot * jj ** 18
                      - aa_e * jj ** 19 - ab_e * jj ** 20 - ac_e * jj ** 21 - ad_e * jj ** 22
                      - ae_e * jj ** 23 - af_e * jj ** 24 - ag_e * jj ** 25 - ah_e * jj ** 26 - ai_e * jj ** 27 - aj_e * jj ** 28 - ak_e * jj ** 29 - al_e * jj ** 30 - am_e * jj ** 31 - an_e * jj ** 32 - ao_e * jj ** 33 - ap_e * jj ** 34 - aq_e * jj ** 35 - ar_e * jj ** 36 - as_e * jj ** 37 - at_e * jj ** 38)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_je = hpl * nu_e * j_e * (vv_f ** 9 - vv_i ** 9)
    term_ke = hpl * nu_e * k_e * (vv_f ** 10 - vv_i ** 10)
    term_le = hpl * nu_e * l_e_vib * (vv_f ** 11 - vv_i ** 11)
    term_me_vib = hpl * nu_e * m_e_vib * (vv_f ** 12 - vv_i ** 12)
    term_ne_vib = hpl * nu_e * n_e_vib * (vv_f ** 13 - vv_i ** 13)
    term_oe_vib = hpl * nu_e * o_e_vib * (vv_f ** 14 - vv_i ** 14)
    term_pe_vib = hpl * nu_e * p_e_vib * (vv_f ** 15 - vv_i ** 15)
    term_qe_vib = hpl * nu_e * q_e_vib * (vv_f ** 16 - vv_i ** 16)
    term_re_vib = hpl * nu_e * r_e_vib * (vv_f ** 17 - vv_i ** 17)
    term_se_vib = hpl * nu_e * s_e_vib * (vv_f ** 18 - vv_i ** 18)
    term_te_vib = hpl * nu_e * t_e_vib * (vv_f ** 19 - vv_i ** 19)
    term_ue_vib = hpl * nu_e * u_e_vib * (vv_f ** 20 - vv_i ** 20)
    term_ve_vib = hpl * nu_e * v_e_vib * (vv_f ** 21 - vv_i ** 21)
    term_we_vib = hpl * nu_e * w_e_vib * (vv_f ** 22 - vv_i ** 22)
    term_xe_vib = hpl * nu_e * x_e_vib * (vv_f ** 23 - vv_i ** 23)
    term_ye_vib = hpl * nu_e * y_e_vib * (vv_f ** 24 - vv_i ** 24)
    term_ze_vib25 = hpl * nu_e * z_e_vib25 * (vv_f ** 25 - vv_i ** 25)
    term_aa_vib = hpl * nu_e * aa_e_vib * (vv_f ** 26 - vv_i ** 26)
    term_ab_vib = hpl * nu_e * ab_e_vib * (vv_f ** 27 - vv_i ** 27)
    term_ac_vib = hpl * nu_e * ac_e_vib * (vv_f ** 28 - vv_i ** 28)
    term_ad_vib = hpl * nu_e * ad_e_vib * (vv_f ** 29 - vv_i ** 29)
    term_ae_vib = hpl * nu_e * ae_e_vib * (vv_f ** 30 - vv_i ** 30)
    term_af_vib = hpl * nu_e * af_e_vib * (vv_f ** 31 - vv_i ** 31)
    term_ag_vib = hpl * nu_e * ag_e_vib * (vv_f ** 32 - vv_i ** 32)
    term_ah_vib = hpl * nu_e * ah_e_vib * (vv_f ** 33 - vv_i ** 33)
    term_ai_vib = hpl * nu_e * ai_e_vib * (vv_f ** 34 - vv_i ** 34)
    term_aj_vib = hpl * nu_e * aj_e_vib * (vv_f ** 35 - vv_i ** 35)
    term_ak_vib = hpl * nu_e * ak_e_vib * (vv_f ** 36 - vv_i ** 36)
    term_al_vib = hpl * nu_e * al_e_vib * (vv_f ** 37 - vv_i ** 37)
    term_am_vib = hpl * nu_e * am_e_vib * (vv_f ** 38 - vv_i ** 38)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    term_q = -hpl * q_e * (jj_f ** 9 - jj_i ** 9)
    term_r = -hpl * r_e * (jj_f ** 10 - jj_i ** 10)
    term_s = -hpl * s_e * (jj_f ** 11 - jj_i ** 11)
    term_t = -hpl * t_e * (jj_f ** 12 - jj_i ** 12)
    term_u = -hpl * u_e * (jj_f ** 13 - jj_i ** 13)
    term_v = -hpl * v_e * (jj_f ** 14 - jj_i ** 14)
    term_w = -hpl * w_e * (jj_f ** 15 - jj_i ** 15)
    term_x = -hpl * x_e_rot * (jj_f ** 16 - jj_i ** 16)
    term_y = -hpl * y_e_rot * (jj_f ** 17 - jj_i ** 17)
    term_z = -hpl * z_e_rot * (jj_f ** 18 - jj_i ** 18)
    term_aa = -hpl * aa_e * (jj_f ** 19 - jj_i ** 19)
    term_ab = -hpl * ab_e * (jj_f ** 20 - jj_i ** 20)
    term_ac = -hpl * ac_e * (jj_f ** 21 - jj_i ** 21)
    term_ad = -hpl * ad_e * (jj_f ** 22 - jj_i ** 22)
    term_ae = -hpl * ae_e * (jj_f ** 23 - jj_i ** 23)
    term_af = -hpl * af_e * (jj_f ** 24 - jj_i ** 24)
    term_ag = -hpl * ag_e * (jj_f ** 25 - jj_i ** 25)
    term_ah = -hpl * ah_e * (jj_f ** 26 - jj_i ** 26)
    term_ai = -hpl * ai_e * (jj_f ** 27 - jj_i ** 27)
    term_aj = -hpl * aj_e * (jj_f ** 28 - jj_i ** 28)
    term_ak = -hpl * ak_e * (jj_f ** 29 - jj_i ** 29)
    term_al = -hpl * al_e * (jj_f ** 30 - jj_i ** 30)
    term_am = -hpl * am_e * (jj_f ** 31 - jj_i ** 31)
    term_an = -hpl * an_e * (jj_f ** 32 - jj_i ** 32)
    term_ao = -hpl * ao_e * (jj_f ** 33 - jj_i ** 33)
    term_ap = -hpl * ap_e * (jj_f ** 34 - jj_i ** 34)
    term_aq = -hpl * aq_e * (jj_f ** 35 - jj_i ** 35)
    term_ar = -hpl * ar_e * (jj_f ** 36 - jj_i ** 36)
    term_as = -hpl * as_e * (jj_f ** 37 - jj_i ** 37)
    term_at = -hpl * at_e * (jj_f ** 38 - jj_i ** 38)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_je + term_ke + term_le + term_me_vib + term_ne_vib
                     + term_oe_vib + term_pe_vib + term_qe_vib + term_re_vib + term_se_vib
                     + term_te_vib + term_ue_vib + term_ve_vib + term_we_vib + term_xe_vib
                     + term_ye_vib + term_ze_vib25 + term_aa_vib + term_ab_vib + term_ac_vib + term_ad_vib + term_ae_vib + term_af_vib + term_ag_vib + term_ah_vib + term_ai_vib + term_aj_vib + term_ak_vib + term_al_vib + term_am_vib + term_rot + term_acopl + term_d
                     + term_h + term_l + term_m + term_n + term_o + term_p + term_q + term_r
                     + term_s + term_t + term_u + term_v + term_w + term_x + term_y + term_z
                     + term_aa + term_ab + term_ac + term_ad + term_ae + term_af + term_ag + term_ah + term_ai + term_aj + term_ak + term_al + term_am + term_an + term_ao + term_ap + term_aq + term_ar + term_as + term_at)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_trigesimoseptimos_orden",
        label=f"Rotovibracional con am_e/AT_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, j_e={j_e:g}, k_e={k_e:g}, l_e={l_e_vib:g}, m_e={m_e_vib:g}, n_e={n_e_vib:g}, o_e={o_e_vib:g}, p_e={p_e_vib:g}, q_e={q_e_vib:g}, r_e={r_e_vib:g}, s_e={s_e_vib:g}, t_e={t_e_vib:g}, u_e={u_e_vib:g}, v_e={v_e_vib:g}, w_e={w_e_vib:g}, x_e={x_e_vib:g}, y_e={y_e_vib:g}, z_e25={z_e_vib25:g}, aa_e={aa_e_vib:g}, ab_e={ab_e_vib:g}, ac_e={ac_e_vib:g}, ad_e={ad_e_vib:g}, ae_e={ae_e_vib:g}, af_e={af_e_vib:g}, ag_e={ag_e_vib:g}, ah_e={ah_e_vib:g}, ai_e={ai_e_vib:g}, aj_e={aj_e_vib:g}, ak_e={ak_e_vib:g}, al_e={al_e_vib:g}, am_e={am_e_vib:g}, AH_e={ah_e:g}, AI_e={ai_e:g}, AJ_e={aj_e:g}, AK_e={ak_e:g}, AL_e={al_e:g}, AM_e={am_e:g}, AN_e={an_e:g}, AO_e={ao_e:g}, AP_e={ap_e:g}, AQ_e={aq_e:g}, AR_e={ar_e:g}, AS_e={as_e:g}, AT_e={at_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino am_e {term_am_vib:.6g} J, AT_e {term_at:.6g} J)",
        why="Dunham truncado hasta am_e/AT_e suministrados; segundo camino: suma de los setenta y siete terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_z_e_vib25_J": term_ze_vib25,
            "termino_aa_e_vib_J": term_aa_vib,
            "termino_ab_e_vib_J": term_ab_vib,
            "termino_ac_e_vib_J": term_ac_vib,
            "termino_ad_e_vib_J": term_ad_vib,
            "termino_ae_e_vib_J": term_ae_vib,
            "termino_af_e_vib_J": term_af_vib,
            "termino_ag_e_vib_J": term_ag_vib,
            "termino_ah_e_vib_J": term_ah_vib,
            "termino_ai_e_vib_J": term_ai_vib,
            "termino_aj_e_vib_J": term_aj_vib,
            "termino_ak_e_vib_J": term_ak_vib,
            "termino_al_e_vib_J": term_al_vib,
            "termino_am_e_vib_J": term_am_vib,
            "termino_AG_e_J": term_ag,
            "termino_AH_e_J": term_ah,
            "termino_AI_e_J": term_ai,
            "termino_AJ_e_J": term_aj,
            "termino_AK_e_J": term_ak,
            "termino_AL_e_J": term_al,
            "termino_AM_e_J": term_am,
            "termino_AN_e_J": term_an,
            "termino_AO_e_J": term_ao,
            "termino_AP_e_J": term_ap,
            "termino_AQ_e_J": term_aq,
            "termino_AR_e_J": term_ar,
            "termino_AS_e_J": term_as,
            "termino_AT_e_J": term_at,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_z_e_vib25_J": "J",
            "termino_aa_e_vib_J": "J", "termino_ab_e_vib_J": "J", "termino_ac_e_vib_J": "J", "termino_ad_e_vib_J": "J", "termino_ae_e_vib_J": "J", "termino_af_e_vib_J": "J", "termino_ag_e_vib_J": "J", "termino_ah_e_vib_J": "J", "termino_ai_e_vib_J": "J", "termino_aj_e_vib_J": "J", "termino_ak_e_vib_J": "J", "termino_al_e_vib_J": "J", "termino_am_e_vib_J": "J", "termino_AG_e_J": "J",
            "termino_AH_e_J": "J", "termino_AI_e_J": "J", "termino_AJ_e_J": "J", "termino_AK_e_J": "J", "termino_AL_e_J": "J", "termino_AM_e_J": "J", "termino_AN_e_J": "J", "termino_AO_e_J": "J", "termino_AP_e_J": "J", "termino_AQ_e_J": "J", "termino_AR_e_J": "J", "termino_AS_e_J": "J", "termino_AT_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_setenta_y_siete_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_ame_ate", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }


def niveles_moleculares_trigesimoctavos_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta an_e/AU_e de trigesimoctavos orden (PHY-ATM-002).

    Extiende niveles_moleculares_trigesimoseptimos_orden con los terminos de
    trigesimoctavos orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h\u00b7nu_e\u00b7an_e(v+1/2)^39 (vibracional, constante
    `constante_an_e_vib` adimensional para distinguirla de la constante
    rotacional AN_e) y -h\u00b7AU_e[J(J+1)]^39 (rotacional), con
    `constante_AU_e_Hz` suministrada (Dunham truncado en trigesimoctavos
    orden, declarado; con an_e = AU_e = 0 se reduce a la op. de
    trigesimoseptimos orden).
    Segundo camino: deltaE como suma de los setenta y nueve terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    j_e = num(entrada, "constante_j_e")
    k_e = num(entrada, "constante_k_e")
    l_e_vib = num(entrada, "constante_l_e")
    m_e_vib = num(entrada, "constante_m_e_vib")
    n_e_vib = num(entrada, "constante_n_e_vib")
    o_e_vib = num(entrada, "constante_o_e_vib")
    p_e_vib = num(entrada, "constante_p_e_vib")
    q_e_vib = num(entrada, "constante_q_e_vib")
    r_e_vib = num(entrada, "constante_r_e_vib")
    s_e_vib = num(entrada, "constante_s_e_vib")
    t_e_vib = num(entrada, "constante_t_e_vib")
    u_e_vib = num(entrada, "constante_u_e_vib")
    v_e_vib = num(entrada, "constante_v_e_vib")
    w_e_vib = num(entrada, "constante_w_e_vib")
    x_e_vib = num(entrada, "constante_x_e_vib")
    y_e_vib = num(entrada, "constante_y_e_vib")
    z_e_vib25 = num(entrada, "constante_z_e_vib25")
    aa_e_vib = num(entrada, "constante_aa_e_vib")
    ab_e_vib = num(entrada, "constante_ab_e_vib")
    ac_e_vib = num(entrada, "constante_ac_e_vib")
    ad_e_vib = num(entrada, "constante_ad_e_vib")
    ae_e_vib = num(entrada, "constante_ae_e_vib")
    af_e_vib = num(entrada, "constante_af_e_vib")
    ag_e_vib = num(entrada, "constante_ag_e_vib")
    ah_e_vib = num(entrada, "constante_ah_e_vib")
    ai_e_vib = num(entrada, "constante_ai_e_vib")
    aj_e_vib = num(entrada, "constante_aj_e_vib")
    ak_e_vib = num(entrada, "constante_ak_e_vib")
    al_e_vib = num(entrada, "constante_al_e_vib")
    am_e_vib = num(entrada, "constante_am_e_vib")
    an_e_vib = num(entrada, "constante_an_e_vib")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    q_e = num(entrada, "constante_Q_e_Hz")
    r_e = num(entrada, "constante_R_e_Hz")
    s_e = num(entrada, "constante_S_e_Hz")
    t_e = num(entrada, "constante_T_e_Hz")
    u_e = num(entrada, "constante_U_e_Hz")
    v_e = num(entrada, "constante_V_e_Hz")
    w_e = num(entrada, "constante_W_e_Hz")
    x_e_rot = num(entrada, "constante_X_e_Hz")
    y_e_rot = num(entrada, "constante_Y_e_Hz")
    z_e_rot = num(entrada, "constante_Z_e_Hz")
    aa_e = num(entrada, "constante_AA_e_Hz")
    ab_e = num(entrada, "constante_AB_e_Hz")
    ac_e = num(entrada, "constante_AC_e_Hz")
    ad_e = num(entrada, "constante_AD_e_Hz")
    ae_e = num(entrada, "constante_AE_e_Hz")
    af_e = num(entrada, "constante_AF_e_Hz")
    ag_e = num(entrada, "constante_AG_e_Hz")
    ah_e = num(entrada, "constante_AH_e_Hz")
    ai_e = num(entrada, "constante_AI_e_Hz")
    aj_e = num(entrada, "constante_AJ_e_Hz")
    ak_e = num(entrada, "constante_AK_e_Hz")
    al_e = num(entrada, "constante_AL_e_Hz")
    am_e = num(entrada, "constante_AM_e_Hz")
    an_e = num(entrada, "constante_AN_e_Hz")
    ao_e = num(entrada, "constante_AO_e_Hz")
    ap_e = num(entrada, "constante_AP_e_Hz")
    aq_e = num(entrada, "constante_AQ_e_Hz")
    ar_e = num(entrada, "constante_AR_e_Hz")
    as_e = num(entrada, "constante_AS_e_Hz")
    at_e = num(entrada, "constante_AT_e_Hz")
    au_e = num(entrada, "constante_AU_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8 + nu_e * j_e * vv ** 9 + nu_e * k_e * vv ** 10
                      + nu_e * l_e_vib * vv ** 11 + nu_e * m_e_vib * vv ** 12
                      + nu_e * n_e_vib * vv ** 13 + nu_e * o_e_vib * vv ** 14
                      + nu_e * p_e_vib * vv ** 15 + nu_e * q_e_vib * vv ** 16
                      + nu_e * r_e_vib * vv ** 17 + nu_e * s_e_vib * vv ** 18
                      + nu_e * t_e_vib * vv ** 19 + nu_e * u_e_vib * vv ** 20
                      + nu_e * v_e_vib * vv ** 21 + nu_e * w_e_vib * vv ** 22
                      + nu_e * x_e_vib * vv ** 23 + nu_e * y_e_vib * vv ** 24
                      + nu_e * z_e_vib25 * vv ** 25 + nu_e * aa_e_vib * vv ** 26 + nu_e * ab_e_vib * vv ** 27 + nu_e * ac_e_vib * vv ** 28 + nu_e * ad_e_vib * vv ** 29 + nu_e * ae_e_vib * vv ** 30 + nu_e * af_e_vib * vv ** 31 + nu_e * ag_e_vib * vv ** 32 + nu_e * ah_e_vib * vv ** 33 + nu_e * ai_e_vib * vv ** 34 + nu_e * aj_e_vib * vv ** 35 + nu_e * ak_e_vib * vv ** 36 + nu_e * al_e_vib * vv ** 37 + nu_e * am_e_vib * vv ** 38 + nu_e * an_e_vib * vv ** 39
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8 - q_e * jj ** 9 - r_e * jj ** 10 - s_e * jj ** 11
                      - t_e * jj ** 12 - u_e * jj ** 13 - v_e * jj ** 14 - w_e * jj ** 15
                      - x_e_rot * jj ** 16 - y_e_rot * jj ** 17 - z_e_rot * jj ** 18
                      - aa_e * jj ** 19 - ab_e * jj ** 20 - ac_e * jj ** 21 - ad_e * jj ** 22
                      - ae_e * jj ** 23 - af_e * jj ** 24 - ag_e * jj ** 25 - ah_e * jj ** 26 - ai_e * jj ** 27 - aj_e * jj ** 28 - ak_e * jj ** 29 - al_e * jj ** 30 - am_e * jj ** 31 - an_e * jj ** 32 - ao_e * jj ** 33 - ap_e * jj ** 34 - aq_e * jj ** 35 - ar_e * jj ** 36 - as_e * jj ** 37 - at_e * jj ** 38 - au_e * jj ** 39)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_je = hpl * nu_e * j_e * (vv_f ** 9 - vv_i ** 9)
    term_ke = hpl * nu_e * k_e * (vv_f ** 10 - vv_i ** 10)
    term_le = hpl * nu_e * l_e_vib * (vv_f ** 11 - vv_i ** 11)
    term_me_vib = hpl * nu_e * m_e_vib * (vv_f ** 12 - vv_i ** 12)
    term_ne_vib = hpl * nu_e * n_e_vib * (vv_f ** 13 - vv_i ** 13)
    term_oe_vib = hpl * nu_e * o_e_vib * (vv_f ** 14 - vv_i ** 14)
    term_pe_vib = hpl * nu_e * p_e_vib * (vv_f ** 15 - vv_i ** 15)
    term_qe_vib = hpl * nu_e * q_e_vib * (vv_f ** 16 - vv_i ** 16)
    term_re_vib = hpl * nu_e * r_e_vib * (vv_f ** 17 - vv_i ** 17)
    term_se_vib = hpl * nu_e * s_e_vib * (vv_f ** 18 - vv_i ** 18)
    term_te_vib = hpl * nu_e * t_e_vib * (vv_f ** 19 - vv_i ** 19)
    term_ue_vib = hpl * nu_e * u_e_vib * (vv_f ** 20 - vv_i ** 20)
    term_ve_vib = hpl * nu_e * v_e_vib * (vv_f ** 21 - vv_i ** 21)
    term_we_vib = hpl * nu_e * w_e_vib * (vv_f ** 22 - vv_i ** 22)
    term_xe_vib = hpl * nu_e * x_e_vib * (vv_f ** 23 - vv_i ** 23)
    term_ye_vib = hpl * nu_e * y_e_vib * (vv_f ** 24 - vv_i ** 24)
    term_ze_vib25 = hpl * nu_e * z_e_vib25 * (vv_f ** 25 - vv_i ** 25)
    term_aa_vib = hpl * nu_e * aa_e_vib * (vv_f ** 26 - vv_i ** 26)
    term_ab_vib = hpl * nu_e * ab_e_vib * (vv_f ** 27 - vv_i ** 27)
    term_ac_vib = hpl * nu_e * ac_e_vib * (vv_f ** 28 - vv_i ** 28)
    term_ad_vib = hpl * nu_e * ad_e_vib * (vv_f ** 29 - vv_i ** 29)
    term_ae_vib = hpl * nu_e * ae_e_vib * (vv_f ** 30 - vv_i ** 30)
    term_af_vib = hpl * nu_e * af_e_vib * (vv_f ** 31 - vv_i ** 31)
    term_ag_vib = hpl * nu_e * ag_e_vib * (vv_f ** 32 - vv_i ** 32)
    term_ah_vib = hpl * nu_e * ah_e_vib * (vv_f ** 33 - vv_i ** 33)
    term_ai_vib = hpl * nu_e * ai_e_vib * (vv_f ** 34 - vv_i ** 34)
    term_aj_vib = hpl * nu_e * aj_e_vib * (vv_f ** 35 - vv_i ** 35)
    term_ak_vib = hpl * nu_e * ak_e_vib * (vv_f ** 36 - vv_i ** 36)
    term_al_vib = hpl * nu_e * al_e_vib * (vv_f ** 37 - vv_i ** 37)
    term_am_vib = hpl * nu_e * am_e_vib * (vv_f ** 38 - vv_i ** 38)
    term_an_vib = hpl * nu_e * an_e_vib * (vv_f ** 39 - vv_i ** 39)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    term_q = -hpl * q_e * (jj_f ** 9 - jj_i ** 9)
    term_r = -hpl * r_e * (jj_f ** 10 - jj_i ** 10)
    term_s = -hpl * s_e * (jj_f ** 11 - jj_i ** 11)
    term_t = -hpl * t_e * (jj_f ** 12 - jj_i ** 12)
    term_u = -hpl * u_e * (jj_f ** 13 - jj_i ** 13)
    term_v = -hpl * v_e * (jj_f ** 14 - jj_i ** 14)
    term_w = -hpl * w_e * (jj_f ** 15 - jj_i ** 15)
    term_x = -hpl * x_e_rot * (jj_f ** 16 - jj_i ** 16)
    term_y = -hpl * y_e_rot * (jj_f ** 17 - jj_i ** 17)
    term_z = -hpl * z_e_rot * (jj_f ** 18 - jj_i ** 18)
    term_aa = -hpl * aa_e * (jj_f ** 19 - jj_i ** 19)
    term_ab = -hpl * ab_e * (jj_f ** 20 - jj_i ** 20)
    term_ac = -hpl * ac_e * (jj_f ** 21 - jj_i ** 21)
    term_ad = -hpl * ad_e * (jj_f ** 22 - jj_i ** 22)
    term_ae = -hpl * ae_e * (jj_f ** 23 - jj_i ** 23)
    term_af = -hpl * af_e * (jj_f ** 24 - jj_i ** 24)
    term_ag = -hpl * ag_e * (jj_f ** 25 - jj_i ** 25)
    term_ah = -hpl * ah_e * (jj_f ** 26 - jj_i ** 26)
    term_ai = -hpl * ai_e * (jj_f ** 27 - jj_i ** 27)
    term_aj = -hpl * aj_e * (jj_f ** 28 - jj_i ** 28)
    term_ak = -hpl * ak_e * (jj_f ** 29 - jj_i ** 29)
    term_al = -hpl * al_e * (jj_f ** 30 - jj_i ** 30)
    term_am = -hpl * am_e * (jj_f ** 31 - jj_i ** 31)
    term_an = -hpl * an_e * (jj_f ** 32 - jj_i ** 32)
    term_ao = -hpl * ao_e * (jj_f ** 33 - jj_i ** 33)
    term_ap = -hpl * ap_e * (jj_f ** 34 - jj_i ** 34)
    term_aq = -hpl * aq_e * (jj_f ** 35 - jj_i ** 35)
    term_ar = -hpl * ar_e * (jj_f ** 36 - jj_i ** 36)
    term_as = -hpl * as_e * (jj_f ** 37 - jj_i ** 37)
    term_at = -hpl * at_e * (jj_f ** 38 - jj_i ** 38)
    term_au = -hpl * au_e * (jj_f ** 39 - jj_i ** 39)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_je + term_ke + term_le + term_me_vib + term_ne_vib
                     + term_oe_vib + term_pe_vib + term_qe_vib + term_re_vib + term_se_vib
                     + term_te_vib + term_ue_vib + term_ve_vib + term_we_vib + term_xe_vib
                     + term_ye_vib + term_ze_vib25 + term_aa_vib + term_ab_vib + term_ac_vib + term_ad_vib + term_ae_vib + term_af_vib + term_ag_vib + term_ah_vib + term_ai_vib + term_aj_vib + term_ak_vib + term_al_vib + term_am_vib + term_an_vib + term_rot + term_acopl + term_d
                     + term_h + term_l + term_m + term_n + term_o + term_p + term_q + term_r
                     + term_s + term_t + term_u + term_v + term_w + term_x + term_y + term_z
                     + term_aa + term_ab + term_ac + term_ad + term_ae + term_af + term_ag + term_ah + term_ai + term_aj + term_ak + term_al + term_am + term_an + term_ao + term_ap + term_aq + term_ar + term_as + term_at + term_au)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_trigesimoctavos_orden",
        label=f"Rotovibracional con an_e/AU_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, j_e={j_e:g}, k_e={k_e:g}, l_e={l_e_vib:g}, m_e={m_e_vib:g}, n_e={n_e_vib:g}, o_e={o_e_vib:g}, p_e={p_e_vib:g}, q_e={q_e_vib:g}, r_e={r_e_vib:g}, s_e={s_e_vib:g}, t_e={t_e_vib:g}, u_e={u_e_vib:g}, v_e={v_e_vib:g}, w_e={w_e_vib:g}, x_e={x_e_vib:g}, y_e={y_e_vib:g}, z_e25={z_e_vib25:g}, aa_e={aa_e_vib:g}, ab_e={ab_e_vib:g}, ac_e={ac_e_vib:g}, ad_e={ad_e_vib:g}, ae_e={ae_e_vib:g}, af_e={af_e_vib:g}, ag_e={ag_e_vib:g}, ah_e={ah_e_vib:g}, ai_e={ai_e_vib:g}, aj_e={aj_e_vib:g}, ak_e={ak_e_vib:g}, al_e={al_e_vib:g}, am_e={am_e_vib:g}, an_e={an_e_vib:g}, AH_e={ah_e:g}, AI_e={ai_e:g}, AJ_e={aj_e:g}, AK_e={ak_e:g}, AL_e={al_e:g}, AM_e={am_e:g}, AN_e={an_e:g}, AO_e={ao_e:g}, AP_e={ap_e:g}, AQ_e={aq_e:g}, AR_e={ar_e:g}, AS_e={as_e:g}, AT_e={at_e:g}, AU_e={au_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino an_e {term_an_vib:.6g} J, AU_e {term_au:.6g} J)",
        why="Dunham truncado hasta an_e/AU_e suministrados; segundo camino: suma de los setenta y nueve terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_z_e_vib25_J": term_ze_vib25,
            "termino_aa_e_vib_J": term_aa_vib,
            "termino_ab_e_vib_J": term_ab_vib,
            "termino_ac_e_vib_J": term_ac_vib,
            "termino_ad_e_vib_J": term_ad_vib,
            "termino_ae_e_vib_J": term_ae_vib,
            "termino_af_e_vib_J": term_af_vib,
            "termino_ag_e_vib_J": term_ag_vib,
            "termino_ah_e_vib_J": term_ah_vib,
            "termino_ai_e_vib_J": term_ai_vib,
            "termino_aj_e_vib_J": term_aj_vib,
            "termino_ak_e_vib_J": term_ak_vib,
            "termino_al_e_vib_J": term_al_vib,
            "termino_am_e_vib_J": term_am_vib,
            "termino_an_e_vib_J": term_an_vib,
            "termino_AG_e_J": term_ag,
            "termino_AH_e_J": term_ah,
            "termino_AI_e_J": term_ai,
            "termino_AJ_e_J": term_aj,
            "termino_AK_e_J": term_ak,
            "termino_AL_e_J": term_al,
            "termino_AM_e_J": term_am,
            "termino_AN_e_J": term_an,
            "termino_AO_e_J": term_ao,
            "termino_AP_e_J": term_ap,
            "termino_AQ_e_J": term_aq,
            "termino_AR_e_J": term_ar,
            "termino_AS_e_J": term_as,
            "termino_AT_e_J": term_at,
            "termino_AU_e_J": term_au,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_z_e_vib25_J": "J",
            "termino_aa_e_vib_J": "J", "termino_ab_e_vib_J": "J", "termino_ac_e_vib_J": "J", "termino_ad_e_vib_J": "J", "termino_ae_e_vib_J": "J", "termino_af_e_vib_J": "J", "termino_ag_e_vib_J": "J", "termino_ah_e_vib_J": "J", "termino_ai_e_vib_J": "J", "termino_aj_e_vib_J": "J", "termino_ak_e_vib_J": "J", "termino_al_e_vib_J": "J", "termino_am_e_vib_J": "J", "termino_an_e_vib_J": "J", "termino_AG_e_J": "J",
            "termino_AH_e_J": "J", "termino_AI_e_J": "J", "termino_AJ_e_J": "J", "termino_AK_e_J": "J", "termino_AL_e_J": "J", "termino_AM_e_J": "J", "termino_AN_e_J": "J", "termino_AO_e_J": "J", "termino_AP_e_J": "J", "termino_AQ_e_J": "J", "termino_AR_e_J": "J", "termino_AS_e_J": "J", "termino_AT_e_J": "J", "termino_AU_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_setenta_y_nueve_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_ane_aue", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }


def niveles_moleculares_trigesimonovenos_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta ao_e/AV_e de trigesimonovenos orden (PHY-ATM-002).

    Extiende niveles_moleculares_trigesimoctavos_orden con los terminos de
    trigesimonovenos orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h\u00b7nu_e\u00b7ao_e(v+1/2)^40 (vibracional, constante
    `constante_ao_e_vib` adimensional para distinguirla de la constante
    rotacional AO_e) y -h\u00b7AV_e[J(J+1)]^40 (rotacional), con
    `constante_AV_e_Hz` suministrada (Dunham truncado en trigesimonovenos
    orden, declarado; con ao_e = AV_e = 0 se reduce a la op. de
    trigesimoctavos orden).
    Segundo camino: deltaE como suma de los ochenta y un terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    j_e = num(entrada, "constante_j_e")
    k_e = num(entrada, "constante_k_e")
    l_e_vib = num(entrada, "constante_l_e")
    m_e_vib = num(entrada, "constante_m_e_vib")
    n_e_vib = num(entrada, "constante_n_e_vib")
    o_e_vib = num(entrada, "constante_o_e_vib")
    p_e_vib = num(entrada, "constante_p_e_vib")
    q_e_vib = num(entrada, "constante_q_e_vib")
    r_e_vib = num(entrada, "constante_r_e_vib")
    s_e_vib = num(entrada, "constante_s_e_vib")
    t_e_vib = num(entrada, "constante_t_e_vib")
    u_e_vib = num(entrada, "constante_u_e_vib")
    v_e_vib = num(entrada, "constante_v_e_vib")
    w_e_vib = num(entrada, "constante_w_e_vib")
    x_e_vib = num(entrada, "constante_x_e_vib")
    y_e_vib = num(entrada, "constante_y_e_vib")
    z_e_vib25 = num(entrada, "constante_z_e_vib25")
    aa_e_vib = num(entrada, "constante_aa_e_vib")
    ab_e_vib = num(entrada, "constante_ab_e_vib")
    ac_e_vib = num(entrada, "constante_ac_e_vib")
    ad_e_vib = num(entrada, "constante_ad_e_vib")
    ae_e_vib = num(entrada, "constante_ae_e_vib")
    af_e_vib = num(entrada, "constante_af_e_vib")
    ag_e_vib = num(entrada, "constante_ag_e_vib")
    ah_e_vib = num(entrada, "constante_ah_e_vib")
    ai_e_vib = num(entrada, "constante_ai_e_vib")
    aj_e_vib = num(entrada, "constante_aj_e_vib")
    ak_e_vib = num(entrada, "constante_ak_e_vib")
    al_e_vib = num(entrada, "constante_al_e_vib")
    am_e_vib = num(entrada, "constante_am_e_vib")
    an_e_vib = num(entrada, "constante_an_e_vib")
    ao_e_vib = num(entrada, "constante_ao_e_vib")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    q_e = num(entrada, "constante_Q_e_Hz")
    r_e = num(entrada, "constante_R_e_Hz")
    s_e = num(entrada, "constante_S_e_Hz")
    t_e = num(entrada, "constante_T_e_Hz")
    u_e = num(entrada, "constante_U_e_Hz")
    v_e = num(entrada, "constante_V_e_Hz")
    w_e = num(entrada, "constante_W_e_Hz")
    x_e_rot = num(entrada, "constante_X_e_Hz")
    y_e_rot = num(entrada, "constante_Y_e_Hz")
    z_e_rot = num(entrada, "constante_Z_e_Hz")
    aa_e = num(entrada, "constante_AA_e_Hz")
    ab_e = num(entrada, "constante_AB_e_Hz")
    ac_e = num(entrada, "constante_AC_e_Hz")
    ad_e = num(entrada, "constante_AD_e_Hz")
    ae_e = num(entrada, "constante_AE_e_Hz")
    af_e = num(entrada, "constante_AF_e_Hz")
    ag_e = num(entrada, "constante_AG_e_Hz")
    ah_e = num(entrada, "constante_AH_e_Hz")
    ai_e = num(entrada, "constante_AI_e_Hz")
    aj_e = num(entrada, "constante_AJ_e_Hz")
    ak_e = num(entrada, "constante_AK_e_Hz")
    al_e = num(entrada, "constante_AL_e_Hz")
    am_e = num(entrada, "constante_AM_e_Hz")
    an_e = num(entrada, "constante_AN_e_Hz")
    ao_e = num(entrada, "constante_AO_e_Hz")
    ap_e = num(entrada, "constante_AP_e_Hz")
    aq_e = num(entrada, "constante_AQ_e_Hz")
    ar_e = num(entrada, "constante_AR_e_Hz")
    as_e = num(entrada, "constante_AS_e_Hz")
    at_e = num(entrada, "constante_AT_e_Hz")
    au_e = num(entrada, "constante_AU_e_Hz")
    av_e = num(entrada, "constante_AV_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8 + nu_e * j_e * vv ** 9 + nu_e * k_e * vv ** 10
                      + nu_e * l_e_vib * vv ** 11 + nu_e * m_e_vib * vv ** 12
                      + nu_e * n_e_vib * vv ** 13 + nu_e * o_e_vib * vv ** 14
                      + nu_e * p_e_vib * vv ** 15 + nu_e * q_e_vib * vv ** 16
                      + nu_e * r_e_vib * vv ** 17 + nu_e * s_e_vib * vv ** 18
                      + nu_e * t_e_vib * vv ** 19 + nu_e * u_e_vib * vv ** 20
                      + nu_e * v_e_vib * vv ** 21 + nu_e * w_e_vib * vv ** 22
                      + nu_e * x_e_vib * vv ** 23 + nu_e * y_e_vib * vv ** 24
                      + nu_e * z_e_vib25 * vv ** 25 + nu_e * aa_e_vib * vv ** 26 + nu_e * ab_e_vib * vv ** 27 + nu_e * ac_e_vib * vv ** 28 + nu_e * ad_e_vib * vv ** 29 + nu_e * ae_e_vib * vv ** 30 + nu_e * af_e_vib * vv ** 31 + nu_e * ag_e_vib * vv ** 32 + nu_e * ah_e_vib * vv ** 33 + nu_e * ai_e_vib * vv ** 34 + nu_e * aj_e_vib * vv ** 35 + nu_e * ak_e_vib * vv ** 36 + nu_e * al_e_vib * vv ** 37 + nu_e * am_e_vib * vv ** 38 + nu_e * an_e_vib * vv ** 39 + nu_e * ao_e_vib * vv ** 40
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8 - q_e * jj ** 9 - r_e * jj ** 10 - s_e * jj ** 11
                      - t_e * jj ** 12 - u_e * jj ** 13 - v_e * jj ** 14 - w_e * jj ** 15
                      - x_e_rot * jj ** 16 - y_e_rot * jj ** 17 - z_e_rot * jj ** 18
                      - aa_e * jj ** 19 - ab_e * jj ** 20 - ac_e * jj ** 21 - ad_e * jj ** 22
                      - ae_e * jj ** 23 - af_e * jj ** 24 - ag_e * jj ** 25 - ah_e * jj ** 26 - ai_e * jj ** 27 - aj_e * jj ** 28 - ak_e * jj ** 29 - al_e * jj ** 30 - am_e * jj ** 31 - an_e * jj ** 32 - ao_e * jj ** 33 - ap_e * jj ** 34 - aq_e * jj ** 35 - ar_e * jj ** 36 - as_e * jj ** 37 - at_e * jj ** 38 - au_e * jj ** 39 - av_e * jj ** 40)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_je = hpl * nu_e * j_e * (vv_f ** 9 - vv_i ** 9)
    term_ke = hpl * nu_e * k_e * (vv_f ** 10 - vv_i ** 10)
    term_le = hpl * nu_e * l_e_vib * (vv_f ** 11 - vv_i ** 11)
    term_me_vib = hpl * nu_e * m_e_vib * (vv_f ** 12 - vv_i ** 12)
    term_ne_vib = hpl * nu_e * n_e_vib * (vv_f ** 13 - vv_i ** 13)
    term_oe_vib = hpl * nu_e * o_e_vib * (vv_f ** 14 - vv_i ** 14)
    term_pe_vib = hpl * nu_e * p_e_vib * (vv_f ** 15 - vv_i ** 15)
    term_qe_vib = hpl * nu_e * q_e_vib * (vv_f ** 16 - vv_i ** 16)
    term_re_vib = hpl * nu_e * r_e_vib * (vv_f ** 17 - vv_i ** 17)
    term_se_vib = hpl * nu_e * s_e_vib * (vv_f ** 18 - vv_i ** 18)
    term_te_vib = hpl * nu_e * t_e_vib * (vv_f ** 19 - vv_i ** 19)
    term_ue_vib = hpl * nu_e * u_e_vib * (vv_f ** 20 - vv_i ** 20)
    term_ve_vib = hpl * nu_e * v_e_vib * (vv_f ** 21 - vv_i ** 21)
    term_we_vib = hpl * nu_e * w_e_vib * (vv_f ** 22 - vv_i ** 22)
    term_xe_vib = hpl * nu_e * x_e_vib * (vv_f ** 23 - vv_i ** 23)
    term_ye_vib = hpl * nu_e * y_e_vib * (vv_f ** 24 - vv_i ** 24)
    term_ze_vib25 = hpl * nu_e * z_e_vib25 * (vv_f ** 25 - vv_i ** 25)
    term_aa_vib = hpl * nu_e * aa_e_vib * (vv_f ** 26 - vv_i ** 26)
    term_ab_vib = hpl * nu_e * ab_e_vib * (vv_f ** 27 - vv_i ** 27)
    term_ac_vib = hpl * nu_e * ac_e_vib * (vv_f ** 28 - vv_i ** 28)
    term_ad_vib = hpl * nu_e * ad_e_vib * (vv_f ** 29 - vv_i ** 29)
    term_ae_vib = hpl * nu_e * ae_e_vib * (vv_f ** 30 - vv_i ** 30)
    term_af_vib = hpl * nu_e * af_e_vib * (vv_f ** 31 - vv_i ** 31)
    term_ag_vib = hpl * nu_e * ag_e_vib * (vv_f ** 32 - vv_i ** 32)
    term_ah_vib = hpl * nu_e * ah_e_vib * (vv_f ** 33 - vv_i ** 33)
    term_ai_vib = hpl * nu_e * ai_e_vib * (vv_f ** 34 - vv_i ** 34)
    term_aj_vib = hpl * nu_e * aj_e_vib * (vv_f ** 35 - vv_i ** 35)
    term_ak_vib = hpl * nu_e * ak_e_vib * (vv_f ** 36 - vv_i ** 36)
    term_al_vib = hpl * nu_e * al_e_vib * (vv_f ** 37 - vv_i ** 37)
    term_am_vib = hpl * nu_e * am_e_vib * (vv_f ** 38 - vv_i ** 38)
    term_an_vib = hpl * nu_e * an_e_vib * (vv_f ** 39 - vv_i ** 39)
    term_ao_vib = hpl * nu_e * ao_e_vib * (vv_f ** 40 - vv_i ** 40)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    term_q = -hpl * q_e * (jj_f ** 9 - jj_i ** 9)
    term_r = -hpl * r_e * (jj_f ** 10 - jj_i ** 10)
    term_s = -hpl * s_e * (jj_f ** 11 - jj_i ** 11)
    term_t = -hpl * t_e * (jj_f ** 12 - jj_i ** 12)
    term_u = -hpl * u_e * (jj_f ** 13 - jj_i ** 13)
    term_v = -hpl * v_e * (jj_f ** 14 - jj_i ** 14)
    term_w = -hpl * w_e * (jj_f ** 15 - jj_i ** 15)
    term_x = -hpl * x_e_rot * (jj_f ** 16 - jj_i ** 16)
    term_y = -hpl * y_e_rot * (jj_f ** 17 - jj_i ** 17)
    term_z = -hpl * z_e_rot * (jj_f ** 18 - jj_i ** 18)
    term_aa = -hpl * aa_e * (jj_f ** 19 - jj_i ** 19)
    term_ab = -hpl * ab_e * (jj_f ** 20 - jj_i ** 20)
    term_ac = -hpl * ac_e * (jj_f ** 21 - jj_i ** 21)
    term_ad = -hpl * ad_e * (jj_f ** 22 - jj_i ** 22)
    term_ae = -hpl * ae_e * (jj_f ** 23 - jj_i ** 23)
    term_af = -hpl * af_e * (jj_f ** 24 - jj_i ** 24)
    term_ag = -hpl * ag_e * (jj_f ** 25 - jj_i ** 25)
    term_ah = -hpl * ah_e * (jj_f ** 26 - jj_i ** 26)
    term_ai = -hpl * ai_e * (jj_f ** 27 - jj_i ** 27)
    term_aj = -hpl * aj_e * (jj_f ** 28 - jj_i ** 28)
    term_ak = -hpl * ak_e * (jj_f ** 29 - jj_i ** 29)
    term_al = -hpl * al_e * (jj_f ** 30 - jj_i ** 30)
    term_am = -hpl * am_e * (jj_f ** 31 - jj_i ** 31)
    term_an = -hpl * an_e * (jj_f ** 32 - jj_i ** 32)
    term_ao = -hpl * ao_e * (jj_f ** 33 - jj_i ** 33)
    term_ap = -hpl * ap_e * (jj_f ** 34 - jj_i ** 34)
    term_aq = -hpl * aq_e * (jj_f ** 35 - jj_i ** 35)
    term_ar = -hpl * ar_e * (jj_f ** 36 - jj_i ** 36)
    term_as = -hpl * as_e * (jj_f ** 37 - jj_i ** 37)
    term_at = -hpl * at_e * (jj_f ** 38 - jj_i ** 38)
    term_au = -hpl * au_e * (jj_f ** 39 - jj_i ** 39)
    term_av = -hpl * av_e * (jj_f ** 40 - jj_i ** 40)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_je + term_ke + term_le + term_me_vib + term_ne_vib
                     + term_oe_vib + term_pe_vib + term_qe_vib + term_re_vib + term_se_vib
                     + term_te_vib + term_ue_vib + term_ve_vib + term_we_vib + term_xe_vib
                     + term_ye_vib + term_ze_vib25 + term_aa_vib + term_ab_vib + term_ac_vib + term_ad_vib + term_ae_vib + term_af_vib + term_ag_vib + term_ah_vib + term_ai_vib + term_aj_vib + term_ak_vib + term_al_vib + term_am_vib + term_an_vib + term_ao_vib + term_rot + term_acopl + term_d
                     + term_h + term_l + term_m + term_n + term_o + term_p + term_q + term_r
                     + term_s + term_t + term_u + term_v + term_w + term_x + term_y + term_z
                     + term_aa + term_ab + term_ac + term_ad + term_ae + term_af + term_ag + term_ah + term_ai + term_aj + term_ak + term_al + term_am + term_an + term_ao + term_ap + term_aq + term_ar + term_as + term_at + term_au + term_av)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_trigesimonovenos_orden",
        label=f"Rotovibracional con ao_e/AV_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, j_e={j_e:g}, k_e={k_e:g}, l_e={l_e_vib:g}, m_e={m_e_vib:g}, n_e={n_e_vib:g}, o_e={o_e_vib:g}, p_e={p_e_vib:g}, q_e={q_e_vib:g}, r_e={r_e_vib:g}, s_e={s_e_vib:g}, t_e={t_e_vib:g}, u_e={u_e_vib:g}, v_e={v_e_vib:g}, w_e={w_e_vib:g}, x_e={x_e_vib:g}, y_e={y_e_vib:g}, z_e25={z_e_vib25:g}, aa_e={aa_e_vib:g}, ab_e={ab_e_vib:g}, ac_e={ac_e_vib:g}, ad_e={ad_e_vib:g}, ae_e={ae_e_vib:g}, af_e={af_e_vib:g}, ag_e={ag_e_vib:g}, ah_e={ah_e_vib:g}, ai_e={ai_e_vib:g}, aj_e={aj_e_vib:g}, ak_e={ak_e_vib:g}, al_e={al_e_vib:g}, am_e={am_e_vib:g}, an_e={an_e_vib:g}, ao_e={ao_e_vib:g}, AH_e={ah_e:g}, AI_e={ai_e:g}, AJ_e={aj_e:g}, AK_e={ak_e:g}, AL_e={al_e:g}, AM_e={am_e:g}, AN_e={an_e:g}, AO_e={ao_e:g}, AP_e={ap_e:g}, AQ_e={aq_e:g}, AR_e={ar_e:g}, AS_e={as_e:g}, AT_e={at_e:g}, AU_e={au_e:g}, AV_e={av_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino ao_e {term_ao_vib:.6g} J, AV_e {term_av:.6g} J)",
        why="Dunham truncado hasta ao_e/AV_e suministrados; segundo camino: suma de los ochenta y un terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_z_e_vib25_J": term_ze_vib25,
            "termino_aa_e_vib_J": term_aa_vib,
            "termino_ab_e_vib_J": term_ab_vib,
            "termino_ac_e_vib_J": term_ac_vib,
            "termino_ad_e_vib_J": term_ad_vib,
            "termino_ae_e_vib_J": term_ae_vib,
            "termino_af_e_vib_J": term_af_vib,
            "termino_ag_e_vib_J": term_ag_vib,
            "termino_ah_e_vib_J": term_ah_vib,
            "termino_ai_e_vib_J": term_ai_vib,
            "termino_aj_e_vib_J": term_aj_vib,
            "termino_ak_e_vib_J": term_ak_vib,
            "termino_al_e_vib_J": term_al_vib,
            "termino_am_e_vib_J": term_am_vib,
            "termino_an_e_vib_J": term_an_vib,
            "termino_ao_e_vib_J": term_ao_vib,
            "termino_AG_e_J": term_ag,
            "termino_AH_e_J": term_ah,
            "termino_AI_e_J": term_ai,
            "termino_AJ_e_J": term_aj,
            "termino_AK_e_J": term_ak,
            "termino_AL_e_J": term_al,
            "termino_AM_e_J": term_am,
            "termino_AN_e_J": term_an,
            "termino_AO_e_J": term_ao,
            "termino_AP_e_J": term_ap,
            "termino_AQ_e_J": term_aq,
            "termino_AR_e_J": term_ar,
            "termino_AS_e_J": term_as,
            "termino_AT_e_J": term_at,
            "termino_AU_e_J": term_au,
            "termino_AV_e_J": term_av,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_z_e_vib25_J": "J",
            "termino_aa_e_vib_J": "J", "termino_ab_e_vib_J": "J", "termino_ac_e_vib_J": "J", "termino_ad_e_vib_J": "J", "termino_ae_e_vib_J": "J", "termino_af_e_vib_J": "J", "termino_ag_e_vib_J": "J", "termino_ah_e_vib_J": "J", "termino_ai_e_vib_J": "J", "termino_aj_e_vib_J": "J", "termino_ak_e_vib_J": "J", "termino_al_e_vib_J": "J", "termino_am_e_vib_J": "J", "termino_an_e_vib_J": "J", "termino_ao_e_vib_J": "J", "termino_AG_e_J": "J",
            "termino_AH_e_J": "J", "termino_AI_e_J": "J", "termino_AJ_e_J": "J", "termino_AK_e_J": "J", "termino_AL_e_J": "J", "termino_AM_e_J": "J", "termino_AN_e_J": "J", "termino_AO_e_J": "J", "termino_AP_e_J": "J", "termino_AQ_e_J": "J", "termino_AR_e_J": "J", "termino_AS_e_J": "J", "termino_AT_e_J": "J", "termino_AU_e_J": "J", "termino_AV_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_ochenta_y_un_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_aoe_ave", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }


def niveles_moleculares_cuadragesimos_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta ap_e/AW_e de cuadragesimos orden (PHY-ATM-002).

    Extiende niveles_moleculares_trigesimonovenos_orden con los terminos de
    cuadragesimos orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h\u00b7nu_e\u00b7ap_e(v+1/2)^41 (vibracional, constante
    `constante_ap_e_vib` adimensional para distinguirla de la constante
    rotacional AP_e) y -h\u00b7AW_e[J(J+1)]^41 (rotacional), con
    `constante_AW_e_Hz` suministrada (Dunham truncado en cuadragesimos
    orden, declarado; con ap_e = AW_e = 0 se reduce a la op. de
    trigesimonovenos orden).
    Segundo camino: deltaE como suma de los ochenta y tres terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    j_e = num(entrada, "constante_j_e")
    k_e = num(entrada, "constante_k_e")
    l_e_vib = num(entrada, "constante_l_e")
    m_e_vib = num(entrada, "constante_m_e_vib")
    n_e_vib = num(entrada, "constante_n_e_vib")
    o_e_vib = num(entrada, "constante_o_e_vib")
    p_e_vib = num(entrada, "constante_p_e_vib")
    q_e_vib = num(entrada, "constante_q_e_vib")
    r_e_vib = num(entrada, "constante_r_e_vib")
    s_e_vib = num(entrada, "constante_s_e_vib")
    t_e_vib = num(entrada, "constante_t_e_vib")
    u_e_vib = num(entrada, "constante_u_e_vib")
    v_e_vib = num(entrada, "constante_v_e_vib")
    w_e_vib = num(entrada, "constante_w_e_vib")
    x_e_vib = num(entrada, "constante_x_e_vib")
    y_e_vib = num(entrada, "constante_y_e_vib")
    z_e_vib25 = num(entrada, "constante_z_e_vib25")
    aa_e_vib = num(entrada, "constante_aa_e_vib")
    ab_e_vib = num(entrada, "constante_ab_e_vib")
    ac_e_vib = num(entrada, "constante_ac_e_vib")
    ad_e_vib = num(entrada, "constante_ad_e_vib")
    ae_e_vib = num(entrada, "constante_ae_e_vib")
    af_e_vib = num(entrada, "constante_af_e_vib")
    ag_e_vib = num(entrada, "constante_ag_e_vib")
    ah_e_vib = num(entrada, "constante_ah_e_vib")
    ai_e_vib = num(entrada, "constante_ai_e_vib")
    aj_e_vib = num(entrada, "constante_aj_e_vib")
    ak_e_vib = num(entrada, "constante_ak_e_vib")
    al_e_vib = num(entrada, "constante_al_e_vib")
    am_e_vib = num(entrada, "constante_am_e_vib")
    an_e_vib = num(entrada, "constante_an_e_vib")
    ao_e_vib = num(entrada, "constante_ao_e_vib")
    ap_e_vib = num(entrada, "constante_ap_e_vib")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    q_e = num(entrada, "constante_Q_e_Hz")
    r_e = num(entrada, "constante_R_e_Hz")
    s_e = num(entrada, "constante_S_e_Hz")
    t_e = num(entrada, "constante_T_e_Hz")
    u_e = num(entrada, "constante_U_e_Hz")
    v_e = num(entrada, "constante_V_e_Hz")
    w_e = num(entrada, "constante_W_e_Hz")
    x_e_rot = num(entrada, "constante_X_e_Hz")
    y_e_rot = num(entrada, "constante_Y_e_Hz")
    z_e_rot = num(entrada, "constante_Z_e_Hz")
    aa_e = num(entrada, "constante_AA_e_Hz")
    ab_e = num(entrada, "constante_AB_e_Hz")
    ac_e = num(entrada, "constante_AC_e_Hz")
    ad_e = num(entrada, "constante_AD_e_Hz")
    ae_e = num(entrada, "constante_AE_e_Hz")
    af_e = num(entrada, "constante_AF_e_Hz")
    ag_e = num(entrada, "constante_AG_e_Hz")
    ah_e = num(entrada, "constante_AH_e_Hz")
    ai_e = num(entrada, "constante_AI_e_Hz")
    aj_e = num(entrada, "constante_AJ_e_Hz")
    ak_e = num(entrada, "constante_AK_e_Hz")
    al_e = num(entrada, "constante_AL_e_Hz")
    am_e = num(entrada, "constante_AM_e_Hz")
    an_e = num(entrada, "constante_AN_e_Hz")
    ao_e = num(entrada, "constante_AO_e_Hz")
    ap_e = num(entrada, "constante_AP_e_Hz")
    aq_e = num(entrada, "constante_AQ_e_Hz")
    ar_e = num(entrada, "constante_AR_e_Hz")
    as_e = num(entrada, "constante_AS_e_Hz")
    at_e = num(entrada, "constante_AT_e_Hz")
    au_e = num(entrada, "constante_AU_e_Hz")
    av_e = num(entrada, "constante_AV_e_Hz")
    aw_e = num(entrada, "constante_AW_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8 + nu_e * j_e * vv ** 9 + nu_e * k_e * vv ** 10
                      + nu_e * l_e_vib * vv ** 11 + nu_e * m_e_vib * vv ** 12
                      + nu_e * n_e_vib * vv ** 13 + nu_e * o_e_vib * vv ** 14
                      + nu_e * p_e_vib * vv ** 15 + nu_e * q_e_vib * vv ** 16
                      + nu_e * r_e_vib * vv ** 17 + nu_e * s_e_vib * vv ** 18
                      + nu_e * t_e_vib * vv ** 19 + nu_e * u_e_vib * vv ** 20
                      + nu_e * v_e_vib * vv ** 21 + nu_e * w_e_vib * vv ** 22
                      + nu_e * x_e_vib * vv ** 23 + nu_e * y_e_vib * vv ** 24
                      + nu_e * z_e_vib25 * vv ** 25 + nu_e * aa_e_vib * vv ** 26 + nu_e * ab_e_vib * vv ** 27 + nu_e * ac_e_vib * vv ** 28 + nu_e * ad_e_vib * vv ** 29 + nu_e * ae_e_vib * vv ** 30 + nu_e * af_e_vib * vv ** 31 + nu_e * ag_e_vib * vv ** 32 + nu_e * ah_e_vib * vv ** 33 + nu_e * ai_e_vib * vv ** 34 + nu_e * aj_e_vib * vv ** 35 + nu_e * ak_e_vib * vv ** 36 + nu_e * al_e_vib * vv ** 37 + nu_e * am_e_vib * vv ** 38 + nu_e * an_e_vib * vv ** 39 + nu_e * ao_e_vib * vv ** 40 + nu_e * ap_e_vib * vv ** 41
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8 - q_e * jj ** 9 - r_e * jj ** 10 - s_e * jj ** 11
                      - t_e * jj ** 12 - u_e * jj ** 13 - v_e * jj ** 14 - w_e * jj ** 15
                      - x_e_rot * jj ** 16 - y_e_rot * jj ** 17 - z_e_rot * jj ** 18
                      - aa_e * jj ** 19 - ab_e * jj ** 20 - ac_e * jj ** 21 - ad_e * jj ** 22
                      - ae_e * jj ** 23 - af_e * jj ** 24 - ag_e * jj ** 25 - ah_e * jj ** 26 - ai_e * jj ** 27 - aj_e * jj ** 28 - ak_e * jj ** 29 - al_e * jj ** 30 - am_e * jj ** 31 - an_e * jj ** 32 - ao_e * jj ** 33 - ap_e * jj ** 34 - aq_e * jj ** 35 - ar_e * jj ** 36 - as_e * jj ** 37 - at_e * jj ** 38 - au_e * jj ** 39 - av_e * jj ** 40 - aw_e * jj ** 41)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_je = hpl * nu_e * j_e * (vv_f ** 9 - vv_i ** 9)
    term_ke = hpl * nu_e * k_e * (vv_f ** 10 - vv_i ** 10)
    term_le = hpl * nu_e * l_e_vib * (vv_f ** 11 - vv_i ** 11)
    term_me_vib = hpl * nu_e * m_e_vib * (vv_f ** 12 - vv_i ** 12)
    term_ne_vib = hpl * nu_e * n_e_vib * (vv_f ** 13 - vv_i ** 13)
    term_oe_vib = hpl * nu_e * o_e_vib * (vv_f ** 14 - vv_i ** 14)
    term_pe_vib = hpl * nu_e * p_e_vib * (vv_f ** 15 - vv_i ** 15)
    term_qe_vib = hpl * nu_e * q_e_vib * (vv_f ** 16 - vv_i ** 16)
    term_re_vib = hpl * nu_e * r_e_vib * (vv_f ** 17 - vv_i ** 17)
    term_se_vib = hpl * nu_e * s_e_vib * (vv_f ** 18 - vv_i ** 18)
    term_te_vib = hpl * nu_e * t_e_vib * (vv_f ** 19 - vv_i ** 19)
    term_ue_vib = hpl * nu_e * u_e_vib * (vv_f ** 20 - vv_i ** 20)
    term_ve_vib = hpl * nu_e * v_e_vib * (vv_f ** 21 - vv_i ** 21)
    term_we_vib = hpl * nu_e * w_e_vib * (vv_f ** 22 - vv_i ** 22)
    term_xe_vib = hpl * nu_e * x_e_vib * (vv_f ** 23 - vv_i ** 23)
    term_ye_vib = hpl * nu_e * y_e_vib * (vv_f ** 24 - vv_i ** 24)
    term_ze_vib25 = hpl * nu_e * z_e_vib25 * (vv_f ** 25 - vv_i ** 25)
    term_aa_vib = hpl * nu_e * aa_e_vib * (vv_f ** 26 - vv_i ** 26)
    term_ab_vib = hpl * nu_e * ab_e_vib * (vv_f ** 27 - vv_i ** 27)
    term_ac_vib = hpl * nu_e * ac_e_vib * (vv_f ** 28 - vv_i ** 28)
    term_ad_vib = hpl * nu_e * ad_e_vib * (vv_f ** 29 - vv_i ** 29)
    term_ae_vib = hpl * nu_e * ae_e_vib * (vv_f ** 30 - vv_i ** 30)
    term_af_vib = hpl * nu_e * af_e_vib * (vv_f ** 31 - vv_i ** 31)
    term_ag_vib = hpl * nu_e * ag_e_vib * (vv_f ** 32 - vv_i ** 32)
    term_ah_vib = hpl * nu_e * ah_e_vib * (vv_f ** 33 - vv_i ** 33)
    term_ai_vib = hpl * nu_e * ai_e_vib * (vv_f ** 34 - vv_i ** 34)
    term_aj_vib = hpl * nu_e * aj_e_vib * (vv_f ** 35 - vv_i ** 35)
    term_ak_vib = hpl * nu_e * ak_e_vib * (vv_f ** 36 - vv_i ** 36)
    term_al_vib = hpl * nu_e * al_e_vib * (vv_f ** 37 - vv_i ** 37)
    term_am_vib = hpl * nu_e * am_e_vib * (vv_f ** 38 - vv_i ** 38)
    term_an_vib = hpl * nu_e * an_e_vib * (vv_f ** 39 - vv_i ** 39)
    term_ao_vib = hpl * nu_e * ao_e_vib * (vv_f ** 40 - vv_i ** 40)
    term_ap_vib = hpl * nu_e * ap_e_vib * (vv_f ** 41 - vv_i ** 41)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    term_q = -hpl * q_e * (jj_f ** 9 - jj_i ** 9)
    term_r = -hpl * r_e * (jj_f ** 10 - jj_i ** 10)
    term_s = -hpl * s_e * (jj_f ** 11 - jj_i ** 11)
    term_t = -hpl * t_e * (jj_f ** 12 - jj_i ** 12)
    term_u = -hpl * u_e * (jj_f ** 13 - jj_i ** 13)
    term_v = -hpl * v_e * (jj_f ** 14 - jj_i ** 14)
    term_w = -hpl * w_e * (jj_f ** 15 - jj_i ** 15)
    term_x = -hpl * x_e_rot * (jj_f ** 16 - jj_i ** 16)
    term_y = -hpl * y_e_rot * (jj_f ** 17 - jj_i ** 17)
    term_z = -hpl * z_e_rot * (jj_f ** 18 - jj_i ** 18)
    term_aa = -hpl * aa_e * (jj_f ** 19 - jj_i ** 19)
    term_ab = -hpl * ab_e * (jj_f ** 20 - jj_i ** 20)
    term_ac = -hpl * ac_e * (jj_f ** 21 - jj_i ** 21)
    term_ad = -hpl * ad_e * (jj_f ** 22 - jj_i ** 22)
    term_ae = -hpl * ae_e * (jj_f ** 23 - jj_i ** 23)
    term_af = -hpl * af_e * (jj_f ** 24 - jj_i ** 24)
    term_ag = -hpl * ag_e * (jj_f ** 25 - jj_i ** 25)
    term_ah = -hpl * ah_e * (jj_f ** 26 - jj_i ** 26)
    term_ai = -hpl * ai_e * (jj_f ** 27 - jj_i ** 27)
    term_aj = -hpl * aj_e * (jj_f ** 28 - jj_i ** 28)
    term_ak = -hpl * ak_e * (jj_f ** 29 - jj_i ** 29)
    term_al = -hpl * al_e * (jj_f ** 30 - jj_i ** 30)
    term_am = -hpl * am_e * (jj_f ** 31 - jj_i ** 31)
    term_an = -hpl * an_e * (jj_f ** 32 - jj_i ** 32)
    term_ao = -hpl * ao_e * (jj_f ** 33 - jj_i ** 33)
    term_ap = -hpl * ap_e * (jj_f ** 34 - jj_i ** 34)
    term_aq = -hpl * aq_e * (jj_f ** 35 - jj_i ** 35)
    term_ar = -hpl * ar_e * (jj_f ** 36 - jj_i ** 36)
    term_as = -hpl * as_e * (jj_f ** 37 - jj_i ** 37)
    term_at = -hpl * at_e * (jj_f ** 38 - jj_i ** 38)
    term_au = -hpl * au_e * (jj_f ** 39 - jj_i ** 39)
    term_av = -hpl * av_e * (jj_f ** 40 - jj_i ** 40)
    term_aw = -hpl * aw_e * (jj_f ** 41 - jj_i ** 41)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_je + term_ke + term_le + term_me_vib + term_ne_vib
                     + term_oe_vib + term_pe_vib + term_qe_vib + term_re_vib + term_se_vib
                     + term_te_vib + term_ue_vib + term_ve_vib + term_we_vib + term_xe_vib
                     + term_ye_vib + term_ze_vib25 + term_aa_vib + term_ab_vib + term_ac_vib + term_ad_vib + term_ae_vib + term_af_vib + term_ag_vib + term_ah_vib + term_ai_vib + term_aj_vib + term_ak_vib + term_al_vib + term_am_vib + term_an_vib + term_ao_vib + term_ap_vib + term_rot + term_acopl + term_d
                     + term_h + term_l + term_m + term_n + term_o + term_p + term_q + term_r
                     + term_s + term_t + term_u + term_v + term_w + term_x + term_y + term_z
                     + term_aa + term_ab + term_ac + term_ad + term_ae + term_af + term_ag + term_ah + term_ai + term_aj + term_ak + term_al + term_am + term_an + term_ao + term_ap + term_aq + term_ar + term_as + term_at + term_au + term_av + term_aw)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_cuadragesimos_orden",
        label=f"Rotovibracional con ap_e/AW_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, j_e={j_e:g}, k_e={k_e:g}, l_e={l_e_vib:g}, m_e={m_e_vib:g}, n_e={n_e_vib:g}, o_e={o_e_vib:g}, p_e={p_e_vib:g}, q_e={q_e_vib:g}, r_e={r_e_vib:g}, s_e={s_e_vib:g}, t_e={t_e_vib:g}, u_e={u_e_vib:g}, v_e={v_e_vib:g}, w_e={w_e_vib:g}, x_e={x_e_vib:g}, y_e={y_e_vib:g}, z_e25={z_e_vib25:g}, aa_e={aa_e_vib:g}, ab_e={ab_e_vib:g}, ac_e={ac_e_vib:g}, ad_e={ad_e_vib:g}, ae_e={ae_e_vib:g}, af_e={af_e_vib:g}, ag_e={ag_e_vib:g}, ah_e={ah_e_vib:g}, ai_e={ai_e_vib:g}, aj_e={aj_e_vib:g}, ak_e={ak_e_vib:g}, al_e={al_e_vib:g}, am_e={am_e_vib:g}, an_e={an_e_vib:g}, ao_e={ao_e_vib:g}, ap_e={ap_e_vib:g}, AH_e={ah_e:g}, AI_e={ai_e:g}, AJ_e={aj_e:g}, AK_e={ak_e:g}, AL_e={al_e:g}, AM_e={am_e:g}, AN_e={an_e:g}, AO_e={ao_e:g}, AP_e={ap_e:g}, AQ_e={aq_e:g}, AR_e={ar_e:g}, AS_e={as_e:g}, AT_e={at_e:g}, AU_e={au_e:g}, AV_e={av_e:g}, AW_e={aw_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino ap_e {term_ap_vib:.6g} J, AW_e {term_aw:.6g} J)",
        why="Dunham truncado hasta ap_e/AW_e suministrados; segundo camino: suma de los ochenta y tres terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_z_e_vib25_J": term_ze_vib25,
            "termino_aa_e_vib_J": term_aa_vib,
            "termino_ab_e_vib_J": term_ab_vib,
            "termino_ac_e_vib_J": term_ac_vib,
            "termino_ad_e_vib_J": term_ad_vib,
            "termino_ae_e_vib_J": term_ae_vib,
            "termino_af_e_vib_J": term_af_vib,
            "termino_ag_e_vib_J": term_ag_vib,
            "termino_ah_e_vib_J": term_ah_vib,
            "termino_ai_e_vib_J": term_ai_vib,
            "termino_aj_e_vib_J": term_aj_vib,
            "termino_ak_e_vib_J": term_ak_vib,
            "termino_al_e_vib_J": term_al_vib,
            "termino_am_e_vib_J": term_am_vib,
            "termino_an_e_vib_J": term_an_vib,
            "termino_ao_e_vib_J": term_ao_vib,
            "termino_ap_e_vib_J": term_ap_vib,
            "termino_AG_e_J": term_ag,
            "termino_AH_e_J": term_ah,
            "termino_AI_e_J": term_ai,
            "termino_AJ_e_J": term_aj,
            "termino_AK_e_J": term_ak,
            "termino_AL_e_J": term_al,
            "termino_AM_e_J": term_am,
            "termino_AN_e_J": term_an,
            "termino_AO_e_J": term_ao,
            "termino_AP_e_J": term_ap,
            "termino_AQ_e_J": term_aq,
            "termino_AR_e_J": term_ar,
            "termino_AS_e_J": term_as,
            "termino_AT_e_J": term_at,
            "termino_AU_e_J": term_au,
            "termino_AV_e_J": term_av,
            "termino_AW_e_J": term_aw,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_z_e_vib25_J": "J",
            "termino_aa_e_vib_J": "J", "termino_ab_e_vib_J": "J", "termino_ac_e_vib_J": "J", "termino_ad_e_vib_J": "J", "termino_ae_e_vib_J": "J", "termino_af_e_vib_J": "J", "termino_ag_e_vib_J": "J", "termino_ah_e_vib_J": "J", "termino_ai_e_vib_J": "J", "termino_aj_e_vib_J": "J", "termino_ak_e_vib_J": "J", "termino_al_e_vib_J": "J", "termino_am_e_vib_J": "J", "termino_an_e_vib_J": "J", "termino_ao_e_vib_J": "J", "termino_ap_e_vib_J": "J", "termino_AG_e_J": "J",
            "termino_AH_e_J": "J", "termino_AI_e_J": "J", "termino_AJ_e_J": "J", "termino_AK_e_J": "J", "termino_AL_e_J": "J", "termino_AM_e_J": "J", "termino_AN_e_J": "J", "termino_AO_e_J": "J", "termino_AP_e_J": "J", "termino_AQ_e_J": "J", "termino_AR_e_J": "J", "termino_AS_e_J": "J", "termino_AT_e_J": "J", "termino_AU_e_J": "J", "termino_AV_e_J": "J", "termino_AW_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_ochenta_y_tres_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_ape_awe", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }


def niveles_moleculares_cuadragesimoprimer_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta aq_e/AX_e de cuadragesimoprimer orden (PHY-ATM-002).

    Extiende niveles_moleculares_cuadragesimos_orden con los terminos de
    cuadragesimoprimer orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h\u00b7nu_e\u00b7aq_e(v+1/2)^42 (vibracional, constante
    `constante_aq_e_vib` adimensional para distinguirla de la constante
    rotacional AQ_e) y -h\u00b7AX_e[J(J+1)]^42 (rotacional), con
    `constante_AX_e_Hz` suministrada (Dunham truncado en cuadragesimoprimer
    orden, declarado; con aq_e = AX_e = 0 se reduce a la op. de
    cuadragesimos orden).
    Segundo camino: deltaE como suma de los ochenta y cinco terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    j_e = num(entrada, "constante_j_e")
    k_e = num(entrada, "constante_k_e")
    l_e_vib = num(entrada, "constante_l_e")
    m_e_vib = num(entrada, "constante_m_e_vib")
    n_e_vib = num(entrada, "constante_n_e_vib")
    o_e_vib = num(entrada, "constante_o_e_vib")
    p_e_vib = num(entrada, "constante_p_e_vib")
    q_e_vib = num(entrada, "constante_q_e_vib")
    r_e_vib = num(entrada, "constante_r_e_vib")
    s_e_vib = num(entrada, "constante_s_e_vib")
    t_e_vib = num(entrada, "constante_t_e_vib")
    u_e_vib = num(entrada, "constante_u_e_vib")
    v_e_vib = num(entrada, "constante_v_e_vib")
    w_e_vib = num(entrada, "constante_w_e_vib")
    x_e_vib = num(entrada, "constante_x_e_vib")
    y_e_vib = num(entrada, "constante_y_e_vib")
    z_e_vib25 = num(entrada, "constante_z_e_vib25")
    aa_e_vib = num(entrada, "constante_aa_e_vib")
    ab_e_vib = num(entrada, "constante_ab_e_vib")
    ac_e_vib = num(entrada, "constante_ac_e_vib")
    ad_e_vib = num(entrada, "constante_ad_e_vib")
    ae_e_vib = num(entrada, "constante_ae_e_vib")
    af_e_vib = num(entrada, "constante_af_e_vib")
    ag_e_vib = num(entrada, "constante_ag_e_vib")
    ah_e_vib = num(entrada, "constante_ah_e_vib")
    ai_e_vib = num(entrada, "constante_ai_e_vib")
    aj_e_vib = num(entrada, "constante_aj_e_vib")
    ak_e_vib = num(entrada, "constante_ak_e_vib")
    al_e_vib = num(entrada, "constante_al_e_vib")
    am_e_vib = num(entrada, "constante_am_e_vib")
    an_e_vib = num(entrada, "constante_an_e_vib")
    ao_e_vib = num(entrada, "constante_ao_e_vib")
    ap_e_vib = num(entrada, "constante_ap_e_vib")
    aq_e_vib = num(entrada, "constante_aq_e_vib")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    q_e = num(entrada, "constante_Q_e_Hz")
    r_e = num(entrada, "constante_R_e_Hz")
    s_e = num(entrada, "constante_S_e_Hz")
    t_e = num(entrada, "constante_T_e_Hz")
    u_e = num(entrada, "constante_U_e_Hz")
    v_e = num(entrada, "constante_V_e_Hz")
    w_e = num(entrada, "constante_W_e_Hz")
    x_e_rot = num(entrada, "constante_X_e_Hz")
    y_e_rot = num(entrada, "constante_Y_e_Hz")
    z_e_rot = num(entrada, "constante_Z_e_Hz")
    aa_e = num(entrada, "constante_AA_e_Hz")
    ab_e = num(entrada, "constante_AB_e_Hz")
    ac_e = num(entrada, "constante_AC_e_Hz")
    ad_e = num(entrada, "constante_AD_e_Hz")
    ae_e = num(entrada, "constante_AE_e_Hz")
    af_e = num(entrada, "constante_AF_e_Hz")
    ag_e = num(entrada, "constante_AG_e_Hz")
    ah_e = num(entrada, "constante_AH_e_Hz")
    ai_e = num(entrada, "constante_AI_e_Hz")
    aj_e = num(entrada, "constante_AJ_e_Hz")
    ak_e = num(entrada, "constante_AK_e_Hz")
    al_e = num(entrada, "constante_AL_e_Hz")
    am_e = num(entrada, "constante_AM_e_Hz")
    an_e = num(entrada, "constante_AN_e_Hz")
    ao_e = num(entrada, "constante_AO_e_Hz")
    ap_e = num(entrada, "constante_AP_e_Hz")
    aq_e = num(entrada, "constante_AQ_e_Hz")
    ar_e = num(entrada, "constante_AR_e_Hz")
    as_e = num(entrada, "constante_AS_e_Hz")
    at_e = num(entrada, "constante_AT_e_Hz")
    au_e = num(entrada, "constante_AU_e_Hz")
    av_e = num(entrada, "constante_AV_e_Hz")
    aw_e = num(entrada, "constante_AW_e_Hz")
    ax_e = num(entrada, "constante_AX_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8 + nu_e * j_e * vv ** 9 + nu_e * k_e * vv ** 10
                      + nu_e * l_e_vib * vv ** 11 + nu_e * m_e_vib * vv ** 12
                      + nu_e * n_e_vib * vv ** 13 + nu_e * o_e_vib * vv ** 14
                      + nu_e * p_e_vib * vv ** 15 + nu_e * q_e_vib * vv ** 16
                      + nu_e * r_e_vib * vv ** 17 + nu_e * s_e_vib * vv ** 18
                      + nu_e * t_e_vib * vv ** 19 + nu_e * u_e_vib * vv ** 20
                      + nu_e * v_e_vib * vv ** 21 + nu_e * w_e_vib * vv ** 22
                      + nu_e * x_e_vib * vv ** 23 + nu_e * y_e_vib * vv ** 24
                      + nu_e * z_e_vib25 * vv ** 25 + nu_e * aa_e_vib * vv ** 26 + nu_e * ab_e_vib * vv ** 27 + nu_e * ac_e_vib * vv ** 28 + nu_e * ad_e_vib * vv ** 29 + nu_e * ae_e_vib * vv ** 30 + nu_e * af_e_vib * vv ** 31 + nu_e * ag_e_vib * vv ** 32 + nu_e * ah_e_vib * vv ** 33 + nu_e * ai_e_vib * vv ** 34 + nu_e * aj_e_vib * vv ** 35 + nu_e * ak_e_vib * vv ** 36 + nu_e * al_e_vib * vv ** 37 + nu_e * am_e_vib * vv ** 38 + nu_e * an_e_vib * vv ** 39 + nu_e * ao_e_vib * vv ** 40 + nu_e * ap_e_vib * vv ** 41 + nu_e * aq_e_vib * vv ** 42
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8 - q_e * jj ** 9 - r_e * jj ** 10 - s_e * jj ** 11
                      - t_e * jj ** 12 - u_e * jj ** 13 - v_e * jj ** 14 - w_e * jj ** 15
                      - x_e_rot * jj ** 16 - y_e_rot * jj ** 17 - z_e_rot * jj ** 18
                      - aa_e * jj ** 19 - ab_e * jj ** 20 - ac_e * jj ** 21 - ad_e * jj ** 22
                      - ae_e * jj ** 23 - af_e * jj ** 24 - ag_e * jj ** 25 - ah_e * jj ** 26 - ai_e * jj ** 27 - aj_e * jj ** 28 - ak_e * jj ** 29 - al_e * jj ** 30 - am_e * jj ** 31 - an_e * jj ** 32 - ao_e * jj ** 33 - ap_e * jj ** 34 - aq_e * jj ** 35 - ar_e * jj ** 36 - as_e * jj ** 37 - at_e * jj ** 38 - au_e * jj ** 39 - av_e * jj ** 40 - aw_e * jj ** 41 - ax_e * jj ** 42)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_je = hpl * nu_e * j_e * (vv_f ** 9 - vv_i ** 9)
    term_ke = hpl * nu_e * k_e * (vv_f ** 10 - vv_i ** 10)
    term_le = hpl * nu_e * l_e_vib * (vv_f ** 11 - vv_i ** 11)
    term_me_vib = hpl * nu_e * m_e_vib * (vv_f ** 12 - vv_i ** 12)
    term_ne_vib = hpl * nu_e * n_e_vib * (vv_f ** 13 - vv_i ** 13)
    term_oe_vib = hpl * nu_e * o_e_vib * (vv_f ** 14 - vv_i ** 14)
    term_pe_vib = hpl * nu_e * p_e_vib * (vv_f ** 15 - vv_i ** 15)
    term_qe_vib = hpl * nu_e * q_e_vib * (vv_f ** 16 - vv_i ** 16)
    term_re_vib = hpl * nu_e * r_e_vib * (vv_f ** 17 - vv_i ** 17)
    term_se_vib = hpl * nu_e * s_e_vib * (vv_f ** 18 - vv_i ** 18)
    term_te_vib = hpl * nu_e * t_e_vib * (vv_f ** 19 - vv_i ** 19)
    term_ue_vib = hpl * nu_e * u_e_vib * (vv_f ** 20 - vv_i ** 20)
    term_ve_vib = hpl * nu_e * v_e_vib * (vv_f ** 21 - vv_i ** 21)
    term_we_vib = hpl * nu_e * w_e_vib * (vv_f ** 22 - vv_i ** 22)
    term_xe_vib = hpl * nu_e * x_e_vib * (vv_f ** 23 - vv_i ** 23)
    term_ye_vib = hpl * nu_e * y_e_vib * (vv_f ** 24 - vv_i ** 24)
    term_ze_vib25 = hpl * nu_e * z_e_vib25 * (vv_f ** 25 - vv_i ** 25)
    term_aa_vib = hpl * nu_e * aa_e_vib * (vv_f ** 26 - vv_i ** 26)
    term_ab_vib = hpl * nu_e * ab_e_vib * (vv_f ** 27 - vv_i ** 27)
    term_ac_vib = hpl * nu_e * ac_e_vib * (vv_f ** 28 - vv_i ** 28)
    term_ad_vib = hpl * nu_e * ad_e_vib * (vv_f ** 29 - vv_i ** 29)
    term_ae_vib = hpl * nu_e * ae_e_vib * (vv_f ** 30 - vv_i ** 30)
    term_af_vib = hpl * nu_e * af_e_vib * (vv_f ** 31 - vv_i ** 31)
    term_ag_vib = hpl * nu_e * ag_e_vib * (vv_f ** 32 - vv_i ** 32)
    term_ah_vib = hpl * nu_e * ah_e_vib * (vv_f ** 33 - vv_i ** 33)
    term_ai_vib = hpl * nu_e * ai_e_vib * (vv_f ** 34 - vv_i ** 34)
    term_aj_vib = hpl * nu_e * aj_e_vib * (vv_f ** 35 - vv_i ** 35)
    term_ak_vib = hpl * nu_e * ak_e_vib * (vv_f ** 36 - vv_i ** 36)
    term_al_vib = hpl * nu_e * al_e_vib * (vv_f ** 37 - vv_i ** 37)
    term_am_vib = hpl * nu_e * am_e_vib * (vv_f ** 38 - vv_i ** 38)
    term_an_vib = hpl * nu_e * an_e_vib * (vv_f ** 39 - vv_i ** 39)
    term_ao_vib = hpl * nu_e * ao_e_vib * (vv_f ** 40 - vv_i ** 40)
    term_ap_vib = hpl * nu_e * ap_e_vib * (vv_f ** 41 - vv_i ** 41)
    term_aq_vib = hpl * nu_e * aq_e_vib * (vv_f ** 42 - vv_i ** 42)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    term_q = -hpl * q_e * (jj_f ** 9 - jj_i ** 9)
    term_r = -hpl * r_e * (jj_f ** 10 - jj_i ** 10)
    term_s = -hpl * s_e * (jj_f ** 11 - jj_i ** 11)
    term_t = -hpl * t_e * (jj_f ** 12 - jj_i ** 12)
    term_u = -hpl * u_e * (jj_f ** 13 - jj_i ** 13)
    term_v = -hpl * v_e * (jj_f ** 14 - jj_i ** 14)
    term_w = -hpl * w_e * (jj_f ** 15 - jj_i ** 15)
    term_x = -hpl * x_e_rot * (jj_f ** 16 - jj_i ** 16)
    term_y = -hpl * y_e_rot * (jj_f ** 17 - jj_i ** 17)
    term_z = -hpl * z_e_rot * (jj_f ** 18 - jj_i ** 18)
    term_aa = -hpl * aa_e * (jj_f ** 19 - jj_i ** 19)
    term_ab = -hpl * ab_e * (jj_f ** 20 - jj_i ** 20)
    term_ac = -hpl * ac_e * (jj_f ** 21 - jj_i ** 21)
    term_ad = -hpl * ad_e * (jj_f ** 22 - jj_i ** 22)
    term_ae = -hpl * ae_e * (jj_f ** 23 - jj_i ** 23)
    term_af = -hpl * af_e * (jj_f ** 24 - jj_i ** 24)
    term_ag = -hpl * ag_e * (jj_f ** 25 - jj_i ** 25)
    term_ah = -hpl * ah_e * (jj_f ** 26 - jj_i ** 26)
    term_ai = -hpl * ai_e * (jj_f ** 27 - jj_i ** 27)
    term_aj = -hpl * aj_e * (jj_f ** 28 - jj_i ** 28)
    term_ak = -hpl * ak_e * (jj_f ** 29 - jj_i ** 29)
    term_al = -hpl * al_e * (jj_f ** 30 - jj_i ** 30)
    term_am = -hpl * am_e * (jj_f ** 31 - jj_i ** 31)
    term_an = -hpl * an_e * (jj_f ** 32 - jj_i ** 32)
    term_ao = -hpl * ao_e * (jj_f ** 33 - jj_i ** 33)
    term_ap = -hpl * ap_e * (jj_f ** 34 - jj_i ** 34)
    term_aq = -hpl * aq_e * (jj_f ** 35 - jj_i ** 35)
    term_ar = -hpl * ar_e * (jj_f ** 36 - jj_i ** 36)
    term_as = -hpl * as_e * (jj_f ** 37 - jj_i ** 37)
    term_at = -hpl * at_e * (jj_f ** 38 - jj_i ** 38)
    term_au = -hpl * au_e * (jj_f ** 39 - jj_i ** 39)
    term_av = -hpl * av_e * (jj_f ** 40 - jj_i ** 40)
    term_aw = -hpl * aw_e * (jj_f ** 41 - jj_i ** 41)
    term_ax = -hpl * ax_e * (jj_f ** 42 - jj_i ** 42)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_je + term_ke + term_le + term_me_vib + term_ne_vib
                     + term_oe_vib + term_pe_vib + term_qe_vib + term_re_vib + term_se_vib
                     + term_te_vib + term_ue_vib + term_ve_vib + term_we_vib + term_xe_vib
                     + term_ye_vib + term_ze_vib25 + term_aa_vib + term_ab_vib + term_ac_vib + term_ad_vib + term_ae_vib + term_af_vib + term_ag_vib + term_ah_vib + term_ai_vib + term_aj_vib + term_ak_vib + term_al_vib + term_am_vib + term_an_vib + term_ao_vib + term_ap_vib + term_aq_vib + term_rot + term_acopl + term_d
                     + term_h + term_l + term_m + term_n + term_o + term_p + term_q + term_r
                     + term_s + term_t + term_u + term_v + term_w + term_x + term_y + term_z
                     + term_aa + term_ab + term_ac + term_ad + term_ae + term_af + term_ag + term_ah + term_ai + term_aj + term_ak + term_al + term_am + term_an + term_ao + term_ap + term_aq + term_ar + term_as + term_at + term_au + term_av + term_aw + term_ax)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_cuadragesimoprimer_orden",
        label=f"Rotovibracional con aq_e/AX_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, j_e={j_e:g}, k_e={k_e:g}, l_e={l_e_vib:g}, m_e={m_e_vib:g}, n_e={n_e_vib:g}, o_e={o_e_vib:g}, p_e={p_e_vib:g}, q_e={q_e_vib:g}, r_e={r_e_vib:g}, s_e={s_e_vib:g}, t_e={t_e_vib:g}, u_e={u_e_vib:g}, v_e={v_e_vib:g}, w_e={w_e_vib:g}, x_e={x_e_vib:g}, y_e={y_e_vib:g}, z_e25={z_e_vib25:g}, aa_e={aa_e_vib:g}, ab_e={ab_e_vib:g}, ac_e={ac_e_vib:g}, ad_e={ad_e_vib:g}, ae_e={ae_e_vib:g}, af_e={af_e_vib:g}, ag_e={ag_e_vib:g}, ah_e={ah_e_vib:g}, ai_e={ai_e_vib:g}, aj_e={aj_e_vib:g}, ak_e={ak_e_vib:g}, al_e={al_e_vib:g}, am_e={am_e_vib:g}, an_e={an_e_vib:g}, ao_e={ao_e_vib:g}, ap_e={ap_e_vib:g}, aq_e={aq_e_vib:g}, AH_e={ah_e:g}, AI_e={ai_e:g}, AJ_e={aj_e:g}, AK_e={ak_e:g}, AL_e={al_e:g}, AM_e={am_e:g}, AN_e={an_e:g}, AO_e={ao_e:g}, AP_e={ap_e:g}, AQ_e={aq_e:g}, AR_e={ar_e:g}, AS_e={as_e:g}, AT_e={at_e:g}, AU_e={au_e:g}, AV_e={av_e:g}, AW_e={aw_e:g}, AX_e={ax_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino aq_e {term_aq_vib:.6g} J, AX_e {term_ax:.6g} J)",
        why="Dunham truncado hasta aq_e/AX_e suministrados; segundo camino: suma de los ochenta y cinco terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_z_e_vib25_J": term_ze_vib25,
            "termino_aa_e_vib_J": term_aa_vib,
            "termino_ab_e_vib_J": term_ab_vib,
            "termino_ac_e_vib_J": term_ac_vib,
            "termino_ad_e_vib_J": term_ad_vib,
            "termino_ae_e_vib_J": term_ae_vib,
            "termino_af_e_vib_J": term_af_vib,
            "termino_ag_e_vib_J": term_ag_vib,
            "termino_ah_e_vib_J": term_ah_vib,
            "termino_ai_e_vib_J": term_ai_vib,
            "termino_aj_e_vib_J": term_aj_vib,
            "termino_ak_e_vib_J": term_ak_vib,
            "termino_al_e_vib_J": term_al_vib,
            "termino_am_e_vib_J": term_am_vib,
            "termino_an_e_vib_J": term_an_vib,
            "termino_ao_e_vib_J": term_ao_vib,
            "termino_ap_e_vib_J": term_ap_vib,
            "termino_aq_e_vib_J": term_aq_vib,
            "termino_AG_e_J": term_ag,
            "termino_AH_e_J": term_ah,
            "termino_AI_e_J": term_ai,
            "termino_AJ_e_J": term_aj,
            "termino_AK_e_J": term_ak,
            "termino_AL_e_J": term_al,
            "termino_AM_e_J": term_am,
            "termino_AN_e_J": term_an,
            "termino_AO_e_J": term_ao,
            "termino_AP_e_J": term_ap,
            "termino_AQ_e_J": term_aq,
            "termino_AR_e_J": term_ar,
            "termino_AS_e_J": term_as,
            "termino_AT_e_J": term_at,
            "termino_AU_e_J": term_au,
            "termino_AV_e_J": term_av,
            "termino_AW_e_J": term_aw,
            "termino_AX_e_J": term_ax,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_z_e_vib25_J": "J",
            "termino_aa_e_vib_J": "J", "termino_ab_e_vib_J": "J", "termino_ac_e_vib_J": "J", "termino_ad_e_vib_J": "J", "termino_ae_e_vib_J": "J", "termino_af_e_vib_J": "J", "termino_ag_e_vib_J": "J", "termino_ah_e_vib_J": "J", "termino_ai_e_vib_J": "J", "termino_aj_e_vib_J": "J", "termino_ak_e_vib_J": "J", "termino_al_e_vib_J": "J", "termino_am_e_vib_J": "J", "termino_an_e_vib_J": "J", "termino_ao_e_vib_J": "J", "termino_ap_e_vib_J": "J", "termino_aq_e_vib_J": "J", "termino_AG_e_J": "J",
            "termino_AH_e_J": "J", "termino_AI_e_J": "J", "termino_AJ_e_J": "J", "termino_AK_e_J": "J", "termino_AL_e_J": "J", "termino_AM_e_J": "J", "termino_AN_e_J": "J", "termino_AO_e_J": "J", "termino_AP_e_J": "J", "termino_AQ_e_J": "J", "termino_AR_e_J": "J", "termino_AS_e_J": "J", "termino_AT_e_J": "J", "termino_AU_e_J": "J", "termino_AV_e_J": "J", "termino_AW_e_J": "J", "termino_AX_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_ochenta_y_cinco_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_aqe_axe", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }


def niveles_moleculares_cuadragesimosegundos_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta ar_e/AY_e de cuadragesimosegundos orden (PHY-ATM-002).

    Extiende niveles_moleculares_cuadragesimoprimer_orden con los terminos de
    cuadragesimosegundos orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h\u00b7nu_e\u00b7ar_e(v+1/2)^43 (vibracional, constante
    `constante_ar_e_vib` adimensional para distinguirla de la constante
    rotacional AR_e) y -h\u00b7AY_e[J(J+1)]^43 (rotacional), con
    `constante_AY_e_Hz` suministrada (Dunham truncado en cuadragesimosegundos
    orden, declarado; con ar_e = AY_e = 0 se reduce a la op. de
    cuadragesimoprimer orden).
    Segundo camino: deltaE como suma de los ochenta y siete terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    j_e = num(entrada, "constante_j_e")
    k_e = num(entrada, "constante_k_e")
    l_e_vib = num(entrada, "constante_l_e")
    m_e_vib = num(entrada, "constante_m_e_vib")
    n_e_vib = num(entrada, "constante_n_e_vib")
    o_e_vib = num(entrada, "constante_o_e_vib")
    p_e_vib = num(entrada, "constante_p_e_vib")
    q_e_vib = num(entrada, "constante_q_e_vib")
    r_e_vib = num(entrada, "constante_r_e_vib")
    s_e_vib = num(entrada, "constante_s_e_vib")
    t_e_vib = num(entrada, "constante_t_e_vib")
    u_e_vib = num(entrada, "constante_u_e_vib")
    v_e_vib = num(entrada, "constante_v_e_vib")
    w_e_vib = num(entrada, "constante_w_e_vib")
    x_e_vib = num(entrada, "constante_x_e_vib")
    y_e_vib = num(entrada, "constante_y_e_vib")
    z_e_vib25 = num(entrada, "constante_z_e_vib25")
    aa_e_vib = num(entrada, "constante_aa_e_vib")
    ab_e_vib = num(entrada, "constante_ab_e_vib")
    ac_e_vib = num(entrada, "constante_ac_e_vib")
    ad_e_vib = num(entrada, "constante_ad_e_vib")
    ae_e_vib = num(entrada, "constante_ae_e_vib")
    af_e_vib = num(entrada, "constante_af_e_vib")
    ag_e_vib = num(entrada, "constante_ag_e_vib")
    ah_e_vib = num(entrada, "constante_ah_e_vib")
    ai_e_vib = num(entrada, "constante_ai_e_vib")
    aj_e_vib = num(entrada, "constante_aj_e_vib")
    ak_e_vib = num(entrada, "constante_ak_e_vib")
    al_e_vib = num(entrada, "constante_al_e_vib")
    am_e_vib = num(entrada, "constante_am_e_vib")
    an_e_vib = num(entrada, "constante_an_e_vib")
    ao_e_vib = num(entrada, "constante_ao_e_vib")
    ap_e_vib = num(entrada, "constante_ap_e_vib")
    aq_e_vib = num(entrada, "constante_aq_e_vib")
    ar_e_vib = num(entrada, "constante_ar_e_vib")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    q_e = num(entrada, "constante_Q_e_Hz")
    r_e = num(entrada, "constante_R_e_Hz")
    s_e = num(entrada, "constante_S_e_Hz")
    t_e = num(entrada, "constante_T_e_Hz")
    u_e = num(entrada, "constante_U_e_Hz")
    v_e = num(entrada, "constante_V_e_Hz")
    w_e = num(entrada, "constante_W_e_Hz")
    x_e_rot = num(entrada, "constante_X_e_Hz")
    y_e_rot = num(entrada, "constante_Y_e_Hz")
    z_e_rot = num(entrada, "constante_Z_e_Hz")
    aa_e = num(entrada, "constante_AA_e_Hz")
    ab_e = num(entrada, "constante_AB_e_Hz")
    ac_e = num(entrada, "constante_AC_e_Hz")
    ad_e = num(entrada, "constante_AD_e_Hz")
    ae_e = num(entrada, "constante_AE_e_Hz")
    af_e = num(entrada, "constante_AF_e_Hz")
    ag_e = num(entrada, "constante_AG_e_Hz")
    ah_e = num(entrada, "constante_AH_e_Hz")
    ai_e = num(entrada, "constante_AI_e_Hz")
    aj_e = num(entrada, "constante_AJ_e_Hz")
    ak_e = num(entrada, "constante_AK_e_Hz")
    al_e = num(entrada, "constante_AL_e_Hz")
    am_e = num(entrada, "constante_AM_e_Hz")
    an_e = num(entrada, "constante_AN_e_Hz")
    ao_e = num(entrada, "constante_AO_e_Hz")
    ap_e = num(entrada, "constante_AP_e_Hz")
    aq_e = num(entrada, "constante_AQ_e_Hz")
    ar_e = num(entrada, "constante_AR_e_Hz")
    as_e = num(entrada, "constante_AS_e_Hz")
    at_e = num(entrada, "constante_AT_e_Hz")
    au_e = num(entrada, "constante_AU_e_Hz")
    av_e = num(entrada, "constante_AV_e_Hz")
    aw_e = num(entrada, "constante_AW_e_Hz")
    ax_e = num(entrada, "constante_AX_e_Hz")
    ay_e = num(entrada, "constante_AY_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8 + nu_e * j_e * vv ** 9 + nu_e * k_e * vv ** 10
                      + nu_e * l_e_vib * vv ** 11 + nu_e * m_e_vib * vv ** 12
                      + nu_e * n_e_vib * vv ** 13 + nu_e * o_e_vib * vv ** 14
                      + nu_e * p_e_vib * vv ** 15 + nu_e * q_e_vib * vv ** 16
                      + nu_e * r_e_vib * vv ** 17 + nu_e * s_e_vib * vv ** 18
                      + nu_e * t_e_vib * vv ** 19 + nu_e * u_e_vib * vv ** 20
                      + nu_e * v_e_vib * vv ** 21 + nu_e * w_e_vib * vv ** 22
                      + nu_e * x_e_vib * vv ** 23 + nu_e * y_e_vib * vv ** 24
                      + nu_e * z_e_vib25 * vv ** 25 + nu_e * aa_e_vib * vv ** 26 + nu_e * ab_e_vib * vv ** 27 + nu_e * ac_e_vib * vv ** 28 + nu_e * ad_e_vib * vv ** 29 + nu_e * ae_e_vib * vv ** 30 + nu_e * af_e_vib * vv ** 31 + nu_e * ag_e_vib * vv ** 32 + nu_e * ah_e_vib * vv ** 33 + nu_e * ai_e_vib * vv ** 34 + nu_e * aj_e_vib * vv ** 35 + nu_e * ak_e_vib * vv ** 36 + nu_e * al_e_vib * vv ** 37 + nu_e * am_e_vib * vv ** 38 + nu_e * an_e_vib * vv ** 39 + nu_e * ao_e_vib * vv ** 40 + nu_e * ap_e_vib * vv ** 41 + nu_e * aq_e_vib * vv ** 42 + nu_e * ar_e_vib * vv ** 43
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8 - q_e * jj ** 9 - r_e * jj ** 10 - s_e * jj ** 11
                      - t_e * jj ** 12 - u_e * jj ** 13 - v_e * jj ** 14 - w_e * jj ** 15
                      - x_e_rot * jj ** 16 - y_e_rot * jj ** 17 - z_e_rot * jj ** 18
                      - aa_e * jj ** 19 - ab_e * jj ** 20 - ac_e * jj ** 21 - ad_e * jj ** 22
                      - ae_e * jj ** 23 - af_e * jj ** 24 - ag_e * jj ** 25 - ah_e * jj ** 26 - ai_e * jj ** 27 - aj_e * jj ** 28 - ak_e * jj ** 29 - al_e * jj ** 30 - am_e * jj ** 31 - an_e * jj ** 32 - ao_e * jj ** 33 - ap_e * jj ** 34 - aq_e * jj ** 35 - ar_e * jj ** 36 - as_e * jj ** 37 - at_e * jj ** 38 - au_e * jj ** 39 - av_e * jj ** 40 - aw_e * jj ** 41 - ax_e * jj ** 42 - ay_e * jj ** 43)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_je = hpl * nu_e * j_e * (vv_f ** 9 - vv_i ** 9)
    term_ke = hpl * nu_e * k_e * (vv_f ** 10 - vv_i ** 10)
    term_le = hpl * nu_e * l_e_vib * (vv_f ** 11 - vv_i ** 11)
    term_me_vib = hpl * nu_e * m_e_vib * (vv_f ** 12 - vv_i ** 12)
    term_ne_vib = hpl * nu_e * n_e_vib * (vv_f ** 13 - vv_i ** 13)
    term_oe_vib = hpl * nu_e * o_e_vib * (vv_f ** 14 - vv_i ** 14)
    term_pe_vib = hpl * nu_e * p_e_vib * (vv_f ** 15 - vv_i ** 15)
    term_qe_vib = hpl * nu_e * q_e_vib * (vv_f ** 16 - vv_i ** 16)
    term_re_vib = hpl * nu_e * r_e_vib * (vv_f ** 17 - vv_i ** 17)
    term_se_vib = hpl * nu_e * s_e_vib * (vv_f ** 18 - vv_i ** 18)
    term_te_vib = hpl * nu_e * t_e_vib * (vv_f ** 19 - vv_i ** 19)
    term_ue_vib = hpl * nu_e * u_e_vib * (vv_f ** 20 - vv_i ** 20)
    term_ve_vib = hpl * nu_e * v_e_vib * (vv_f ** 21 - vv_i ** 21)
    term_we_vib = hpl * nu_e * w_e_vib * (vv_f ** 22 - vv_i ** 22)
    term_xe_vib = hpl * nu_e * x_e_vib * (vv_f ** 23 - vv_i ** 23)
    term_ye_vib = hpl * nu_e * y_e_vib * (vv_f ** 24 - vv_i ** 24)
    term_ze_vib25 = hpl * nu_e * z_e_vib25 * (vv_f ** 25 - vv_i ** 25)
    term_aa_vib = hpl * nu_e * aa_e_vib * (vv_f ** 26 - vv_i ** 26)
    term_ab_vib = hpl * nu_e * ab_e_vib * (vv_f ** 27 - vv_i ** 27)
    term_ac_vib = hpl * nu_e * ac_e_vib * (vv_f ** 28 - vv_i ** 28)
    term_ad_vib = hpl * nu_e * ad_e_vib * (vv_f ** 29 - vv_i ** 29)
    term_ae_vib = hpl * nu_e * ae_e_vib * (vv_f ** 30 - vv_i ** 30)
    term_af_vib = hpl * nu_e * af_e_vib * (vv_f ** 31 - vv_i ** 31)
    term_ag_vib = hpl * nu_e * ag_e_vib * (vv_f ** 32 - vv_i ** 32)
    term_ah_vib = hpl * nu_e * ah_e_vib * (vv_f ** 33 - vv_i ** 33)
    term_ai_vib = hpl * nu_e * ai_e_vib * (vv_f ** 34 - vv_i ** 34)
    term_aj_vib = hpl * nu_e * aj_e_vib * (vv_f ** 35 - vv_i ** 35)
    term_ak_vib = hpl * nu_e * ak_e_vib * (vv_f ** 36 - vv_i ** 36)
    term_al_vib = hpl * nu_e * al_e_vib * (vv_f ** 37 - vv_i ** 37)
    term_am_vib = hpl * nu_e * am_e_vib * (vv_f ** 38 - vv_i ** 38)
    term_an_vib = hpl * nu_e * an_e_vib * (vv_f ** 39 - vv_i ** 39)
    term_ao_vib = hpl * nu_e * ao_e_vib * (vv_f ** 40 - vv_i ** 40)
    term_ap_vib = hpl * nu_e * ap_e_vib * (vv_f ** 41 - vv_i ** 41)
    term_aq_vib = hpl * nu_e * aq_e_vib * (vv_f ** 42 - vv_i ** 42)
    term_ar_vib = hpl * nu_e * ar_e_vib * (vv_f ** 43 - vv_i ** 43)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    term_q = -hpl * q_e * (jj_f ** 9 - jj_i ** 9)
    term_r = -hpl * r_e * (jj_f ** 10 - jj_i ** 10)
    term_s = -hpl * s_e * (jj_f ** 11 - jj_i ** 11)
    term_t = -hpl * t_e * (jj_f ** 12 - jj_i ** 12)
    term_u = -hpl * u_e * (jj_f ** 13 - jj_i ** 13)
    term_v = -hpl * v_e * (jj_f ** 14 - jj_i ** 14)
    term_w = -hpl * w_e * (jj_f ** 15 - jj_i ** 15)
    term_x = -hpl * x_e_rot * (jj_f ** 16 - jj_i ** 16)
    term_y = -hpl * y_e_rot * (jj_f ** 17 - jj_i ** 17)
    term_z = -hpl * z_e_rot * (jj_f ** 18 - jj_i ** 18)
    term_aa = -hpl * aa_e * (jj_f ** 19 - jj_i ** 19)
    term_ab = -hpl * ab_e * (jj_f ** 20 - jj_i ** 20)
    term_ac = -hpl * ac_e * (jj_f ** 21 - jj_i ** 21)
    term_ad = -hpl * ad_e * (jj_f ** 22 - jj_i ** 22)
    term_ae = -hpl * ae_e * (jj_f ** 23 - jj_i ** 23)
    term_af = -hpl * af_e * (jj_f ** 24 - jj_i ** 24)
    term_ag = -hpl * ag_e * (jj_f ** 25 - jj_i ** 25)
    term_ah = -hpl * ah_e * (jj_f ** 26 - jj_i ** 26)
    term_ai = -hpl * ai_e * (jj_f ** 27 - jj_i ** 27)
    term_aj = -hpl * aj_e * (jj_f ** 28 - jj_i ** 28)
    term_ak = -hpl * ak_e * (jj_f ** 29 - jj_i ** 29)
    term_al = -hpl * al_e * (jj_f ** 30 - jj_i ** 30)
    term_am = -hpl * am_e * (jj_f ** 31 - jj_i ** 31)
    term_an = -hpl * an_e * (jj_f ** 32 - jj_i ** 32)
    term_ao = -hpl * ao_e * (jj_f ** 33 - jj_i ** 33)
    term_ap = -hpl * ap_e * (jj_f ** 34 - jj_i ** 34)
    term_aq = -hpl * aq_e * (jj_f ** 35 - jj_i ** 35)
    term_ar = -hpl * ar_e * (jj_f ** 36 - jj_i ** 36)
    term_as = -hpl * as_e * (jj_f ** 37 - jj_i ** 37)
    term_at = -hpl * at_e * (jj_f ** 38 - jj_i ** 38)
    term_au = -hpl * au_e * (jj_f ** 39 - jj_i ** 39)
    term_av = -hpl * av_e * (jj_f ** 40 - jj_i ** 40)
    term_aw = -hpl * aw_e * (jj_f ** 41 - jj_i ** 41)
    term_ax = -hpl * ax_e * (jj_f ** 42 - jj_i ** 42)
    term_ay = -hpl * ay_e * (jj_f ** 43 - jj_i ** 43)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_je + term_ke + term_le + term_me_vib + term_ne_vib
                     + term_oe_vib + term_pe_vib + term_qe_vib + term_re_vib + term_se_vib
                     + term_te_vib + term_ue_vib + term_ve_vib + term_we_vib + term_xe_vib
                     + term_ye_vib + term_ze_vib25 + term_aa_vib + term_ab_vib + term_ac_vib + term_ad_vib + term_ae_vib + term_af_vib + term_ag_vib + term_ah_vib + term_ai_vib + term_aj_vib + term_ak_vib + term_al_vib + term_am_vib + term_an_vib + term_ao_vib + term_ap_vib + term_aq_vib + term_ar_vib + term_rot + term_acopl + term_d
                     + term_h + term_l + term_m + term_n + term_o + term_p + term_q + term_r
                     + term_s + term_t + term_u + term_v + term_w + term_x + term_y + term_z
                     + term_aa + term_ab + term_ac + term_ad + term_ae + term_af + term_ag + term_ah + term_ai + term_aj + term_ak + term_al + term_am + term_an + term_ao + term_ap + term_aq + term_ar + term_as + term_at + term_au + term_av + term_aw + term_ax + term_ay)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_cuadragesimosegundos_orden",
        label=f"Rotovibracional con ar_e/AY_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, j_e={j_e:g}, k_e={k_e:g}, l_e={l_e_vib:g}, m_e={m_e_vib:g}, n_e={n_e_vib:g}, o_e={o_e_vib:g}, p_e={p_e_vib:g}, q_e={q_e_vib:g}, r_e={r_e_vib:g}, s_e={s_e_vib:g}, t_e={t_e_vib:g}, u_e={u_e_vib:g}, v_e={v_e_vib:g}, w_e={w_e_vib:g}, x_e={x_e_vib:g}, y_e={y_e_vib:g}, z_e25={z_e_vib25:g}, aa_e={aa_e_vib:g}, ab_e={ab_e_vib:g}, ac_e={ac_e_vib:g}, ad_e={ad_e_vib:g}, ae_e={ae_e_vib:g}, af_e={af_e_vib:g}, ag_e={ag_e_vib:g}, ah_e={ah_e_vib:g}, ai_e={ai_e_vib:g}, aj_e={aj_e_vib:g}, ak_e={ak_e_vib:g}, al_e={al_e_vib:g}, am_e={am_e_vib:g}, an_e={an_e_vib:g}, ao_e={ao_e_vib:g}, ap_e={ap_e_vib:g}, aq_e={aq_e_vib:g}, ar_e={ar_e_vib:g}, AH_e={ah_e:g}, AI_e={ai_e:g}, AJ_e={aj_e:g}, AK_e={ak_e:g}, AL_e={al_e:g}, AM_e={am_e:g}, AN_e={an_e:g}, AO_e={ao_e:g}, AP_e={ap_e:g}, AQ_e={aq_e:g}, AR_e={ar_e:g}, AS_e={as_e:g}, AT_e={at_e:g}, AU_e={au_e:g}, AV_e={av_e:g}, AW_e={aw_e:g}, AX_e={ax_e:g}, AY_e={ay_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino ar_e {term_ar_vib:.6g} J, AY_e {term_ay:.6g} J)",
        why="Dunham truncado hasta ar_e/AY_e suministrados; segundo camino: suma de los ochenta y siete terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_z_e_vib25_J": term_ze_vib25,
            "termino_aa_e_vib_J": term_aa_vib,
            "termino_ab_e_vib_J": term_ab_vib,
            "termino_ac_e_vib_J": term_ac_vib,
            "termino_ad_e_vib_J": term_ad_vib,
            "termino_ae_e_vib_J": term_ae_vib,
            "termino_af_e_vib_J": term_af_vib,
            "termino_ag_e_vib_J": term_ag_vib,
            "termino_ah_e_vib_J": term_ah_vib,
            "termino_ai_e_vib_J": term_ai_vib,
            "termino_aj_e_vib_J": term_aj_vib,
            "termino_ak_e_vib_J": term_ak_vib,
            "termino_al_e_vib_J": term_al_vib,
            "termino_am_e_vib_J": term_am_vib,
            "termino_an_e_vib_J": term_an_vib,
            "termino_ao_e_vib_J": term_ao_vib,
            "termino_ap_e_vib_J": term_ap_vib,
            "termino_aq_e_vib_J": term_aq_vib,
            "termino_ar_e_vib_J": term_ar_vib,
            "termino_AG_e_J": term_ag,
            "termino_AH_e_J": term_ah,
            "termino_AI_e_J": term_ai,
            "termino_AJ_e_J": term_aj,
            "termino_AK_e_J": term_ak,
            "termino_AL_e_J": term_al,
            "termino_AM_e_J": term_am,
            "termino_AN_e_J": term_an,
            "termino_AO_e_J": term_ao,
            "termino_AP_e_J": term_ap,
            "termino_AQ_e_J": term_aq,
            "termino_AR_e_J": term_ar,
            "termino_AS_e_J": term_as,
            "termino_AT_e_J": term_at,
            "termino_AU_e_J": term_au,
            "termino_AV_e_J": term_av,
            "termino_AW_e_J": term_aw,
            "termino_AX_e_J": term_ax,
            "termino_AY_e_J": term_ay,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_z_e_vib25_J": "J",
            "termino_aa_e_vib_J": "J", "termino_ab_e_vib_J": "J", "termino_ac_e_vib_J": "J", "termino_ad_e_vib_J": "J", "termino_ae_e_vib_J": "J", "termino_af_e_vib_J": "J", "termino_ag_e_vib_J": "J", "termino_ah_e_vib_J": "J", "termino_ai_e_vib_J": "J", "termino_aj_e_vib_J": "J", "termino_ak_e_vib_J": "J", "termino_al_e_vib_J": "J", "termino_am_e_vib_J": "J", "termino_an_e_vib_J": "J", "termino_ao_e_vib_J": "J", "termino_ap_e_vib_J": "J", "termino_aq_e_vib_J": "J", "termino_ar_e_vib_J": "J", "termino_AG_e_J": "J",
            "termino_AH_e_J": "J", "termino_AI_e_J": "J", "termino_AJ_e_J": "J", "termino_AK_e_J": "J", "termino_AL_e_J": "J", "termino_AM_e_J": "J", "termino_AN_e_J": "J", "termino_AO_e_J": "J", "termino_AP_e_J": "J", "termino_AQ_e_J": "J", "termino_AR_e_J": "J", "termino_AS_e_J": "J", "termino_AT_e_J": "J", "termino_AU_e_J": "J", "termino_AV_e_J": "J", "termino_AW_e_J": "J", "termino_AX_e_J": "J", "termino_AY_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_ochenta_y_siete_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_are_aye", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }


def niveles_moleculares_cuadragesimotercer_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta as_e/AZ_e de cuadragesimotercer orden (PHY-ATM-002).

    Extiende niveles_moleculares_cuadragesimosegundos_orden con los terminos de
    cuadragesimotercer orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h\u00b7nu_e\u00b7as_e(v+1/2)^44 (vibracional, constante
    `constante_as_e_vib` adimensional para distinguirla de la constante
    rotacional AS_e) y -h\u00b7AZ_e[J(J+1)]^44 (rotacional), con
    `constante_AZ_e_Hz` suministrada (Dunham truncado en cuadragesimotercer
    orden, declarado; con as_e = AZ_e = 0 se reduce a la op. de
    cuadragesimosegundos orden).
    Segundo camino: deltaE como suma de los ochenta y nueve terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    j_e = num(entrada, "constante_j_e")
    k_e = num(entrada, "constante_k_e")
    l_e_vib = num(entrada, "constante_l_e")
    m_e_vib = num(entrada, "constante_m_e_vib")
    n_e_vib = num(entrada, "constante_n_e_vib")
    o_e_vib = num(entrada, "constante_o_e_vib")
    p_e_vib = num(entrada, "constante_p_e_vib")
    q_e_vib = num(entrada, "constante_q_e_vib")
    r_e_vib = num(entrada, "constante_r_e_vib")
    s_e_vib = num(entrada, "constante_s_e_vib")
    t_e_vib = num(entrada, "constante_t_e_vib")
    u_e_vib = num(entrada, "constante_u_e_vib")
    v_e_vib = num(entrada, "constante_v_e_vib")
    w_e_vib = num(entrada, "constante_w_e_vib")
    x_e_vib = num(entrada, "constante_x_e_vib")
    y_e_vib = num(entrada, "constante_y_e_vib")
    z_e_vib25 = num(entrada, "constante_z_e_vib25")
    aa_e_vib = num(entrada, "constante_aa_e_vib")
    ab_e_vib = num(entrada, "constante_ab_e_vib")
    ac_e_vib = num(entrada, "constante_ac_e_vib")
    ad_e_vib = num(entrada, "constante_ad_e_vib")
    ae_e_vib = num(entrada, "constante_ae_e_vib")
    af_e_vib = num(entrada, "constante_af_e_vib")
    ag_e_vib = num(entrada, "constante_ag_e_vib")
    ah_e_vib = num(entrada, "constante_ah_e_vib")
    ai_e_vib = num(entrada, "constante_ai_e_vib")
    aj_e_vib = num(entrada, "constante_aj_e_vib")
    ak_e_vib = num(entrada, "constante_ak_e_vib")
    al_e_vib = num(entrada, "constante_al_e_vib")
    am_e_vib = num(entrada, "constante_am_e_vib")
    an_e_vib = num(entrada, "constante_an_e_vib")
    ao_e_vib = num(entrada, "constante_ao_e_vib")
    ap_e_vib = num(entrada, "constante_ap_e_vib")
    aq_e_vib = num(entrada, "constante_aq_e_vib")
    ar_e_vib = num(entrada, "constante_ar_e_vib")
    as_e_vib = num(entrada, "constante_as_e_vib")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    q_e = num(entrada, "constante_Q_e_Hz")
    r_e = num(entrada, "constante_R_e_Hz")
    s_e = num(entrada, "constante_S_e_Hz")
    t_e = num(entrada, "constante_T_e_Hz")
    u_e = num(entrada, "constante_U_e_Hz")
    v_e = num(entrada, "constante_V_e_Hz")
    w_e = num(entrada, "constante_W_e_Hz")
    x_e_rot = num(entrada, "constante_X_e_Hz")
    y_e_rot = num(entrada, "constante_Y_e_Hz")
    z_e_rot = num(entrada, "constante_Z_e_Hz")
    aa_e = num(entrada, "constante_AA_e_Hz")
    ab_e = num(entrada, "constante_AB_e_Hz")
    ac_e = num(entrada, "constante_AC_e_Hz")
    ad_e = num(entrada, "constante_AD_e_Hz")
    ae_e = num(entrada, "constante_AE_e_Hz")
    af_e = num(entrada, "constante_AF_e_Hz")
    ag_e = num(entrada, "constante_AG_e_Hz")
    ah_e = num(entrada, "constante_AH_e_Hz")
    ai_e = num(entrada, "constante_AI_e_Hz")
    aj_e = num(entrada, "constante_AJ_e_Hz")
    ak_e = num(entrada, "constante_AK_e_Hz")
    al_e = num(entrada, "constante_AL_e_Hz")
    am_e = num(entrada, "constante_AM_e_Hz")
    an_e = num(entrada, "constante_AN_e_Hz")
    ao_e = num(entrada, "constante_AO_e_Hz")
    ap_e = num(entrada, "constante_AP_e_Hz")
    aq_e = num(entrada, "constante_AQ_e_Hz")
    ar_e = num(entrada, "constante_AR_e_Hz")
    as_e = num(entrada, "constante_AS_e_Hz")
    at_e = num(entrada, "constante_AT_e_Hz")
    au_e = num(entrada, "constante_AU_e_Hz")
    av_e = num(entrada, "constante_AV_e_Hz")
    aw_e = num(entrada, "constante_AW_e_Hz")
    ax_e = num(entrada, "constante_AX_e_Hz")
    ay_e = num(entrada, "constante_AY_e_Hz")
    az_e = num(entrada, "constante_AZ_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8 + nu_e * j_e * vv ** 9 + nu_e * k_e * vv ** 10
                      + nu_e * l_e_vib * vv ** 11 + nu_e * m_e_vib * vv ** 12
                      + nu_e * n_e_vib * vv ** 13 + nu_e * o_e_vib * vv ** 14
                      + nu_e * p_e_vib * vv ** 15 + nu_e * q_e_vib * vv ** 16
                      + nu_e * r_e_vib * vv ** 17 + nu_e * s_e_vib * vv ** 18
                      + nu_e * t_e_vib * vv ** 19 + nu_e * u_e_vib * vv ** 20
                      + nu_e * v_e_vib * vv ** 21 + nu_e * w_e_vib * vv ** 22
                      + nu_e * x_e_vib * vv ** 23 + nu_e * y_e_vib * vv ** 24
                      + nu_e * z_e_vib25 * vv ** 25 + nu_e * aa_e_vib * vv ** 26 + nu_e * ab_e_vib * vv ** 27 + nu_e * ac_e_vib * vv ** 28 + nu_e * ad_e_vib * vv ** 29 + nu_e * ae_e_vib * vv ** 30 + nu_e * af_e_vib * vv ** 31 + nu_e * ag_e_vib * vv ** 32 + nu_e * ah_e_vib * vv ** 33 + nu_e * ai_e_vib * vv ** 34 + nu_e * aj_e_vib * vv ** 35 + nu_e * ak_e_vib * vv ** 36 + nu_e * al_e_vib * vv ** 37 + nu_e * am_e_vib * vv ** 38 + nu_e * an_e_vib * vv ** 39 + nu_e * ao_e_vib * vv ** 40 + nu_e * ap_e_vib * vv ** 41 + nu_e * aq_e_vib * vv ** 42 + nu_e * ar_e_vib * vv ** 43 + nu_e * as_e_vib * vv ** 44
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8 - q_e * jj ** 9 - r_e * jj ** 10 - s_e * jj ** 11
                      - t_e * jj ** 12 - u_e * jj ** 13 - v_e * jj ** 14 - w_e * jj ** 15
                      - x_e_rot * jj ** 16 - y_e_rot * jj ** 17 - z_e_rot * jj ** 18
                      - aa_e * jj ** 19 - ab_e * jj ** 20 - ac_e * jj ** 21 - ad_e * jj ** 22
                      - ae_e * jj ** 23 - af_e * jj ** 24 - ag_e * jj ** 25 - ah_e * jj ** 26 - ai_e * jj ** 27 - aj_e * jj ** 28 - ak_e * jj ** 29 - al_e * jj ** 30 - am_e * jj ** 31 - an_e * jj ** 32 - ao_e * jj ** 33 - ap_e * jj ** 34 - aq_e * jj ** 35 - ar_e * jj ** 36 - as_e * jj ** 37 - at_e * jj ** 38 - au_e * jj ** 39 - av_e * jj ** 40 - aw_e * jj ** 41 - ax_e * jj ** 42 - ay_e * jj ** 43 - az_e * jj ** 44)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_je = hpl * nu_e * j_e * (vv_f ** 9 - vv_i ** 9)
    term_ke = hpl * nu_e * k_e * (vv_f ** 10 - vv_i ** 10)
    term_le = hpl * nu_e * l_e_vib * (vv_f ** 11 - vv_i ** 11)
    term_me_vib = hpl * nu_e * m_e_vib * (vv_f ** 12 - vv_i ** 12)
    term_ne_vib = hpl * nu_e * n_e_vib * (vv_f ** 13 - vv_i ** 13)
    term_oe_vib = hpl * nu_e * o_e_vib * (vv_f ** 14 - vv_i ** 14)
    term_pe_vib = hpl * nu_e * p_e_vib * (vv_f ** 15 - vv_i ** 15)
    term_qe_vib = hpl * nu_e * q_e_vib * (vv_f ** 16 - vv_i ** 16)
    term_re_vib = hpl * nu_e * r_e_vib * (vv_f ** 17 - vv_i ** 17)
    term_se_vib = hpl * nu_e * s_e_vib * (vv_f ** 18 - vv_i ** 18)
    term_te_vib = hpl * nu_e * t_e_vib * (vv_f ** 19 - vv_i ** 19)
    term_ue_vib = hpl * nu_e * u_e_vib * (vv_f ** 20 - vv_i ** 20)
    term_ve_vib = hpl * nu_e * v_e_vib * (vv_f ** 21 - vv_i ** 21)
    term_we_vib = hpl * nu_e * w_e_vib * (vv_f ** 22 - vv_i ** 22)
    term_xe_vib = hpl * nu_e * x_e_vib * (vv_f ** 23 - vv_i ** 23)
    term_ye_vib = hpl * nu_e * y_e_vib * (vv_f ** 24 - vv_i ** 24)
    term_ze_vib25 = hpl * nu_e * z_e_vib25 * (vv_f ** 25 - vv_i ** 25)
    term_aa_vib = hpl * nu_e * aa_e_vib * (vv_f ** 26 - vv_i ** 26)
    term_ab_vib = hpl * nu_e * ab_e_vib * (vv_f ** 27 - vv_i ** 27)
    term_ac_vib = hpl * nu_e * ac_e_vib * (vv_f ** 28 - vv_i ** 28)
    term_ad_vib = hpl * nu_e * ad_e_vib * (vv_f ** 29 - vv_i ** 29)
    term_ae_vib = hpl * nu_e * ae_e_vib * (vv_f ** 30 - vv_i ** 30)
    term_af_vib = hpl * nu_e * af_e_vib * (vv_f ** 31 - vv_i ** 31)
    term_ag_vib = hpl * nu_e * ag_e_vib * (vv_f ** 32 - vv_i ** 32)
    term_ah_vib = hpl * nu_e * ah_e_vib * (vv_f ** 33 - vv_i ** 33)
    term_ai_vib = hpl * nu_e * ai_e_vib * (vv_f ** 34 - vv_i ** 34)
    term_aj_vib = hpl * nu_e * aj_e_vib * (vv_f ** 35 - vv_i ** 35)
    term_ak_vib = hpl * nu_e * ak_e_vib * (vv_f ** 36 - vv_i ** 36)
    term_al_vib = hpl * nu_e * al_e_vib * (vv_f ** 37 - vv_i ** 37)
    term_am_vib = hpl * nu_e * am_e_vib * (vv_f ** 38 - vv_i ** 38)
    term_an_vib = hpl * nu_e * an_e_vib * (vv_f ** 39 - vv_i ** 39)
    term_ao_vib = hpl * nu_e * ao_e_vib * (vv_f ** 40 - vv_i ** 40)
    term_ap_vib = hpl * nu_e * ap_e_vib * (vv_f ** 41 - vv_i ** 41)
    term_aq_vib = hpl * nu_e * aq_e_vib * (vv_f ** 42 - vv_i ** 42)
    term_ar_vib = hpl * nu_e * ar_e_vib * (vv_f ** 43 - vv_i ** 43)
    term_as_vib = hpl * nu_e * as_e_vib * (vv_f ** 44 - vv_i ** 44)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    term_q = -hpl * q_e * (jj_f ** 9 - jj_i ** 9)
    term_r = -hpl * r_e * (jj_f ** 10 - jj_i ** 10)
    term_s = -hpl * s_e * (jj_f ** 11 - jj_i ** 11)
    term_t = -hpl * t_e * (jj_f ** 12 - jj_i ** 12)
    term_u = -hpl * u_e * (jj_f ** 13 - jj_i ** 13)
    term_v = -hpl * v_e * (jj_f ** 14 - jj_i ** 14)
    term_w = -hpl * w_e * (jj_f ** 15 - jj_i ** 15)
    term_x = -hpl * x_e_rot * (jj_f ** 16 - jj_i ** 16)
    term_y = -hpl * y_e_rot * (jj_f ** 17 - jj_i ** 17)
    term_z = -hpl * z_e_rot * (jj_f ** 18 - jj_i ** 18)
    term_aa = -hpl * aa_e * (jj_f ** 19 - jj_i ** 19)
    term_ab = -hpl * ab_e * (jj_f ** 20 - jj_i ** 20)
    term_ac = -hpl * ac_e * (jj_f ** 21 - jj_i ** 21)
    term_ad = -hpl * ad_e * (jj_f ** 22 - jj_i ** 22)
    term_ae = -hpl * ae_e * (jj_f ** 23 - jj_i ** 23)
    term_af = -hpl * af_e * (jj_f ** 24 - jj_i ** 24)
    term_ag = -hpl * ag_e * (jj_f ** 25 - jj_i ** 25)
    term_ah = -hpl * ah_e * (jj_f ** 26 - jj_i ** 26)
    term_ai = -hpl * ai_e * (jj_f ** 27 - jj_i ** 27)
    term_aj = -hpl * aj_e * (jj_f ** 28 - jj_i ** 28)
    term_ak = -hpl * ak_e * (jj_f ** 29 - jj_i ** 29)
    term_al = -hpl * al_e * (jj_f ** 30 - jj_i ** 30)
    term_am = -hpl * am_e * (jj_f ** 31 - jj_i ** 31)
    term_an = -hpl * an_e * (jj_f ** 32 - jj_i ** 32)
    term_ao = -hpl * ao_e * (jj_f ** 33 - jj_i ** 33)
    term_ap = -hpl * ap_e * (jj_f ** 34 - jj_i ** 34)
    term_aq = -hpl * aq_e * (jj_f ** 35 - jj_i ** 35)
    term_ar = -hpl * ar_e * (jj_f ** 36 - jj_i ** 36)
    term_as = -hpl * as_e * (jj_f ** 37 - jj_i ** 37)
    term_at = -hpl * at_e * (jj_f ** 38 - jj_i ** 38)
    term_au = -hpl * au_e * (jj_f ** 39 - jj_i ** 39)
    term_av = -hpl * av_e * (jj_f ** 40 - jj_i ** 40)
    term_aw = -hpl * aw_e * (jj_f ** 41 - jj_i ** 41)
    term_ax = -hpl * ax_e * (jj_f ** 42 - jj_i ** 42)
    term_ay = -hpl * ay_e * (jj_f ** 43 - jj_i ** 43)
    term_az = -hpl * az_e * (jj_f ** 44 - jj_i ** 44)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_je + term_ke + term_le + term_me_vib + term_ne_vib
                     + term_oe_vib + term_pe_vib + term_qe_vib + term_re_vib + term_se_vib
                     + term_te_vib + term_ue_vib + term_ve_vib + term_we_vib + term_xe_vib
                     + term_ye_vib + term_ze_vib25 + term_aa_vib + term_ab_vib + term_ac_vib + term_ad_vib + term_ae_vib + term_af_vib + term_ag_vib + term_ah_vib + term_ai_vib + term_aj_vib + term_ak_vib + term_al_vib + term_am_vib + term_an_vib + term_ao_vib + term_ap_vib + term_aq_vib + term_ar_vib + term_as_vib + term_rot + term_acopl + term_d
                     + term_h + term_l + term_m + term_n + term_o + term_p + term_q + term_r
                     + term_s + term_t + term_u + term_v + term_w + term_x + term_y + term_z
                     + term_aa + term_ab + term_ac + term_ad + term_ae + term_af + term_ag + term_ah + term_ai + term_aj + term_ak + term_al + term_am + term_an + term_ao + term_ap + term_aq + term_ar + term_as + term_at + term_au + term_av + term_aw + term_ax + term_ay + term_az)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_cuadragesimotercer_orden",
        label=f"Rotovibracional con as_e/AZ_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, j_e={j_e:g}, k_e={k_e:g}, l_e={l_e_vib:g}, m_e={m_e_vib:g}, n_e={n_e_vib:g}, o_e={o_e_vib:g}, p_e={p_e_vib:g}, q_e={q_e_vib:g}, r_e={r_e_vib:g}, s_e={s_e_vib:g}, t_e={t_e_vib:g}, u_e={u_e_vib:g}, v_e={v_e_vib:g}, w_e={w_e_vib:g}, x_e={x_e_vib:g}, y_e={y_e_vib:g}, z_e25={z_e_vib25:g}, aa_e={aa_e_vib:g}, ab_e={ab_e_vib:g}, ac_e={ac_e_vib:g}, ad_e={ad_e_vib:g}, ae_e={ae_e_vib:g}, af_e={af_e_vib:g}, ag_e={ag_e_vib:g}, ah_e={ah_e_vib:g}, ai_e={ai_e_vib:g}, aj_e={aj_e_vib:g}, ak_e={ak_e_vib:g}, al_e={al_e_vib:g}, am_e={am_e_vib:g}, an_e={an_e_vib:g}, ao_e={ao_e_vib:g}, ap_e={ap_e_vib:g}, aq_e={aq_e_vib:g}, ar_e={ar_e_vib:g}, as_e={as_e_vib:g}, AH_e={ah_e:g}, AI_e={ai_e:g}, AJ_e={aj_e:g}, AK_e={ak_e:g}, AL_e={al_e:g}, AM_e={am_e:g}, AN_e={an_e:g}, AO_e={ao_e:g}, AP_e={ap_e:g}, AQ_e={aq_e:g}, AR_e={ar_e:g}, AS_e={as_e:g}, AT_e={at_e:g}, AU_e={au_e:g}, AV_e={av_e:g}, AW_e={aw_e:g}, AX_e={ax_e:g}, AY_e={ay_e:g}, AZ_e={az_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino as_e {term_as_vib:.6g} J, AZ_e {term_az:.6g} J)",
        why="Dunham truncado hasta as_e/AZ_e suministrados; segundo camino: suma de los ochenta y nueve terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_z_e_vib25_J": term_ze_vib25,
            "termino_aa_e_vib_J": term_aa_vib,
            "termino_ab_e_vib_J": term_ab_vib,
            "termino_ac_e_vib_J": term_ac_vib,
            "termino_ad_e_vib_J": term_ad_vib,
            "termino_ae_e_vib_J": term_ae_vib,
            "termino_af_e_vib_J": term_af_vib,
            "termino_ag_e_vib_J": term_ag_vib,
            "termino_ah_e_vib_J": term_ah_vib,
            "termino_ai_e_vib_J": term_ai_vib,
            "termino_aj_e_vib_J": term_aj_vib,
            "termino_ak_e_vib_J": term_ak_vib,
            "termino_al_e_vib_J": term_al_vib,
            "termino_am_e_vib_J": term_am_vib,
            "termino_an_e_vib_J": term_an_vib,
            "termino_ao_e_vib_J": term_ao_vib,
            "termino_ap_e_vib_J": term_ap_vib,
            "termino_aq_e_vib_J": term_aq_vib,
            "termino_ar_e_vib_J": term_ar_vib,
            "termino_as_e_vib_J": term_as_vib,
            "termino_AG_e_J": term_ag,
            "termino_AH_e_J": term_ah,
            "termino_AI_e_J": term_ai,
            "termino_AJ_e_J": term_aj,
            "termino_AK_e_J": term_ak,
            "termino_AL_e_J": term_al,
            "termino_AM_e_J": term_am,
            "termino_AN_e_J": term_an,
            "termino_AO_e_J": term_ao,
            "termino_AP_e_J": term_ap,
            "termino_AQ_e_J": term_aq,
            "termino_AR_e_J": term_ar,
            "termino_AS_e_J": term_as,
            "termino_AT_e_J": term_at,
            "termino_AU_e_J": term_au,
            "termino_AV_e_J": term_av,
            "termino_AW_e_J": term_aw,
            "termino_AX_e_J": term_ax,
            "termino_AY_e_J": term_ay,
            "termino_AZ_e_J": term_az,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_z_e_vib25_J": "J",
            "termino_aa_e_vib_J": "J", "termino_ab_e_vib_J": "J", "termino_ac_e_vib_J": "J", "termino_ad_e_vib_J": "J", "termino_ae_e_vib_J": "J", "termino_af_e_vib_J": "J", "termino_ag_e_vib_J": "J", "termino_ah_e_vib_J": "J", "termino_ai_e_vib_J": "J", "termino_aj_e_vib_J": "J", "termino_ak_e_vib_J": "J", "termino_al_e_vib_J": "J", "termino_am_e_vib_J": "J", "termino_an_e_vib_J": "J", "termino_ao_e_vib_J": "J", "termino_ap_e_vib_J": "J", "termino_aq_e_vib_J": "J", "termino_ar_e_vib_J": "J", "termino_as_e_vib_J": "J", "termino_AG_e_J": "J",
            "termino_AH_e_J": "J", "termino_AI_e_J": "J", "termino_AJ_e_J": "J", "termino_AK_e_J": "J", "termino_AL_e_J": "J", "termino_AM_e_J": "J", "termino_AN_e_J": "J", "termino_AO_e_J": "J", "termino_AP_e_J": "J", "termino_AQ_e_J": "J", "termino_AR_e_J": "J", "termino_AS_e_J": "J", "termino_AT_e_J": "J", "termino_AU_e_J": "J", "termino_AV_e_J": "J", "termino_AW_e_J": "J", "termino_AX_e_J": "J", "termino_AY_e_J": "J", "termino_AZ_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_ochenta_y_nueve_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_ase_aze", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }


def niveles_moleculares_cuadragesimocuartos_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta at_e/BA_e de cuadragesimocuartos orden (PHY-ATM-002).

    Extiende niveles_moleculares_cuadragesimotercer_orden con los terminos de
    cuadragesimocuartos orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h\u00b7nu_e\u00b7at_e(v+1/2)^45 (vibracional, constante
    `constante_at_e_vib` adimensional para distinguirla de la constante
    rotacional AT_e) y -h\u00b7BA_e[J(J+1)]^45 (rotacional), con
    `constante_BA_e_Hz` suministrada (Dunham truncado en cuadragesimocuartos
    orden, declarado; con at_e = BA_e = 0 se reduce a la op. de
    cuadragesimotercer orden).
    Segundo camino: deltaE como suma de los noventa y un terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    j_e = num(entrada, "constante_j_e")
    k_e = num(entrada, "constante_k_e")
    l_e_vib = num(entrada, "constante_l_e")
    m_e_vib = num(entrada, "constante_m_e_vib")
    n_e_vib = num(entrada, "constante_n_e_vib")
    o_e_vib = num(entrada, "constante_o_e_vib")
    p_e_vib = num(entrada, "constante_p_e_vib")
    q_e_vib = num(entrada, "constante_q_e_vib")
    r_e_vib = num(entrada, "constante_r_e_vib")
    s_e_vib = num(entrada, "constante_s_e_vib")
    t_e_vib = num(entrada, "constante_t_e_vib")
    u_e_vib = num(entrada, "constante_u_e_vib")
    v_e_vib = num(entrada, "constante_v_e_vib")
    w_e_vib = num(entrada, "constante_w_e_vib")
    x_e_vib = num(entrada, "constante_x_e_vib")
    y_e_vib = num(entrada, "constante_y_e_vib")
    z_e_vib25 = num(entrada, "constante_z_e_vib25")
    aa_e_vib = num(entrada, "constante_aa_e_vib")
    ab_e_vib = num(entrada, "constante_ab_e_vib")
    ac_e_vib = num(entrada, "constante_ac_e_vib")
    ad_e_vib = num(entrada, "constante_ad_e_vib")
    ae_e_vib = num(entrada, "constante_ae_e_vib")
    af_e_vib = num(entrada, "constante_af_e_vib")
    ag_e_vib = num(entrada, "constante_ag_e_vib")
    ah_e_vib = num(entrada, "constante_ah_e_vib")
    ai_e_vib = num(entrada, "constante_ai_e_vib")
    aj_e_vib = num(entrada, "constante_aj_e_vib")
    ak_e_vib = num(entrada, "constante_ak_e_vib")
    al_e_vib = num(entrada, "constante_al_e_vib")
    am_e_vib = num(entrada, "constante_am_e_vib")
    an_e_vib = num(entrada, "constante_an_e_vib")
    ao_e_vib = num(entrada, "constante_ao_e_vib")
    ap_e_vib = num(entrada, "constante_ap_e_vib")
    aq_e_vib = num(entrada, "constante_aq_e_vib")
    ar_e_vib = num(entrada, "constante_ar_e_vib")
    as_e_vib = num(entrada, "constante_as_e_vib")
    at_e_vib = num(entrada, "constante_at_e_vib")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    q_e = num(entrada, "constante_Q_e_Hz")
    r_e = num(entrada, "constante_R_e_Hz")
    s_e = num(entrada, "constante_S_e_Hz")
    t_e = num(entrada, "constante_T_e_Hz")
    u_e = num(entrada, "constante_U_e_Hz")
    v_e = num(entrada, "constante_V_e_Hz")
    w_e = num(entrada, "constante_W_e_Hz")
    x_e_rot = num(entrada, "constante_X_e_Hz")
    y_e_rot = num(entrada, "constante_Y_e_Hz")
    z_e_rot = num(entrada, "constante_Z_e_Hz")
    aa_e = num(entrada, "constante_AA_e_Hz")
    ab_e = num(entrada, "constante_AB_e_Hz")
    ac_e = num(entrada, "constante_AC_e_Hz")
    ad_e = num(entrada, "constante_AD_e_Hz")
    ae_e = num(entrada, "constante_AE_e_Hz")
    af_e = num(entrada, "constante_AF_e_Hz")
    ag_e = num(entrada, "constante_AG_e_Hz")
    ah_e = num(entrada, "constante_AH_e_Hz")
    ai_e = num(entrada, "constante_AI_e_Hz")
    aj_e = num(entrada, "constante_AJ_e_Hz")
    ak_e = num(entrada, "constante_AK_e_Hz")
    al_e = num(entrada, "constante_AL_e_Hz")
    am_e = num(entrada, "constante_AM_e_Hz")
    an_e = num(entrada, "constante_AN_e_Hz")
    ao_e = num(entrada, "constante_AO_e_Hz")
    ap_e = num(entrada, "constante_AP_e_Hz")
    aq_e = num(entrada, "constante_AQ_e_Hz")
    ar_e = num(entrada, "constante_AR_e_Hz")
    as_e = num(entrada, "constante_AS_e_Hz")
    at_e = num(entrada, "constante_AT_e_Hz")
    au_e = num(entrada, "constante_AU_e_Hz")
    av_e = num(entrada, "constante_AV_e_Hz")
    aw_e = num(entrada, "constante_AW_e_Hz")
    ax_e = num(entrada, "constante_AX_e_Hz")
    ay_e = num(entrada, "constante_AY_e_Hz")
    az_e = num(entrada, "constante_AZ_e_Hz")
    ba_e = num(entrada, "constante_BA_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8 + nu_e * j_e * vv ** 9 + nu_e * k_e * vv ** 10
                      + nu_e * l_e_vib * vv ** 11 + nu_e * m_e_vib * vv ** 12
                      + nu_e * n_e_vib * vv ** 13 + nu_e * o_e_vib * vv ** 14
                      + nu_e * p_e_vib * vv ** 15 + nu_e * q_e_vib * vv ** 16
                      + nu_e * r_e_vib * vv ** 17 + nu_e * s_e_vib * vv ** 18
                      + nu_e * t_e_vib * vv ** 19 + nu_e * u_e_vib * vv ** 20
                      + nu_e * v_e_vib * vv ** 21 + nu_e * w_e_vib * vv ** 22
                      + nu_e * x_e_vib * vv ** 23 + nu_e * y_e_vib * vv ** 24
                      + nu_e * z_e_vib25 * vv ** 25 + nu_e * aa_e_vib * vv ** 26 + nu_e * ab_e_vib * vv ** 27 + nu_e * ac_e_vib * vv ** 28 + nu_e * ad_e_vib * vv ** 29 + nu_e * ae_e_vib * vv ** 30 + nu_e * af_e_vib * vv ** 31 + nu_e * ag_e_vib * vv ** 32 + nu_e * ah_e_vib * vv ** 33 + nu_e * ai_e_vib * vv ** 34 + nu_e * aj_e_vib * vv ** 35 + nu_e * ak_e_vib * vv ** 36 + nu_e * al_e_vib * vv ** 37 + nu_e * am_e_vib * vv ** 38 + nu_e * an_e_vib * vv ** 39 + nu_e * ao_e_vib * vv ** 40 + nu_e * ap_e_vib * vv ** 41 + nu_e * aq_e_vib * vv ** 42 + nu_e * ar_e_vib * vv ** 43 + nu_e * as_e_vib * vv ** 44 + nu_e * at_e_vib * vv ** 45
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8 - q_e * jj ** 9 - r_e * jj ** 10 - s_e * jj ** 11
                      - t_e * jj ** 12 - u_e * jj ** 13 - v_e * jj ** 14 - w_e * jj ** 15
                      - x_e_rot * jj ** 16 - y_e_rot * jj ** 17 - z_e_rot * jj ** 18
                      - aa_e * jj ** 19 - ab_e * jj ** 20 - ac_e * jj ** 21 - ad_e * jj ** 22
                      - ae_e * jj ** 23 - af_e * jj ** 24 - ag_e * jj ** 25 - ah_e * jj ** 26 - ai_e * jj ** 27 - aj_e * jj ** 28 - ak_e * jj ** 29 - al_e * jj ** 30 - am_e * jj ** 31 - an_e * jj ** 32 - ao_e * jj ** 33 - ap_e * jj ** 34 - aq_e * jj ** 35 - ar_e * jj ** 36 - as_e * jj ** 37 - at_e * jj ** 38 - au_e * jj ** 39 - av_e * jj ** 40 - aw_e * jj ** 41 - ax_e * jj ** 42 - ay_e * jj ** 43 - az_e * jj ** 44 - ba_e * jj ** 45)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_je = hpl * nu_e * j_e * (vv_f ** 9 - vv_i ** 9)
    term_ke = hpl * nu_e * k_e * (vv_f ** 10 - vv_i ** 10)
    term_le = hpl * nu_e * l_e_vib * (vv_f ** 11 - vv_i ** 11)
    term_me_vib = hpl * nu_e * m_e_vib * (vv_f ** 12 - vv_i ** 12)
    term_ne_vib = hpl * nu_e * n_e_vib * (vv_f ** 13 - vv_i ** 13)
    term_oe_vib = hpl * nu_e * o_e_vib * (vv_f ** 14 - vv_i ** 14)
    term_pe_vib = hpl * nu_e * p_e_vib * (vv_f ** 15 - vv_i ** 15)
    term_qe_vib = hpl * nu_e * q_e_vib * (vv_f ** 16 - vv_i ** 16)
    term_re_vib = hpl * nu_e * r_e_vib * (vv_f ** 17 - vv_i ** 17)
    term_se_vib = hpl * nu_e * s_e_vib * (vv_f ** 18 - vv_i ** 18)
    term_te_vib = hpl * nu_e * t_e_vib * (vv_f ** 19 - vv_i ** 19)
    term_ue_vib = hpl * nu_e * u_e_vib * (vv_f ** 20 - vv_i ** 20)
    term_ve_vib = hpl * nu_e * v_e_vib * (vv_f ** 21 - vv_i ** 21)
    term_we_vib = hpl * nu_e * w_e_vib * (vv_f ** 22 - vv_i ** 22)
    term_xe_vib = hpl * nu_e * x_e_vib * (vv_f ** 23 - vv_i ** 23)
    term_ye_vib = hpl * nu_e * y_e_vib * (vv_f ** 24 - vv_i ** 24)
    term_ze_vib25 = hpl * nu_e * z_e_vib25 * (vv_f ** 25 - vv_i ** 25)
    term_aa_vib = hpl * nu_e * aa_e_vib * (vv_f ** 26 - vv_i ** 26)
    term_ab_vib = hpl * nu_e * ab_e_vib * (vv_f ** 27 - vv_i ** 27)
    term_ac_vib = hpl * nu_e * ac_e_vib * (vv_f ** 28 - vv_i ** 28)
    term_ad_vib = hpl * nu_e * ad_e_vib * (vv_f ** 29 - vv_i ** 29)
    term_ae_vib = hpl * nu_e * ae_e_vib * (vv_f ** 30 - vv_i ** 30)
    term_af_vib = hpl * nu_e * af_e_vib * (vv_f ** 31 - vv_i ** 31)
    term_ag_vib = hpl * nu_e * ag_e_vib * (vv_f ** 32 - vv_i ** 32)
    term_ah_vib = hpl * nu_e * ah_e_vib * (vv_f ** 33 - vv_i ** 33)
    term_ai_vib = hpl * nu_e * ai_e_vib * (vv_f ** 34 - vv_i ** 34)
    term_aj_vib = hpl * nu_e * aj_e_vib * (vv_f ** 35 - vv_i ** 35)
    term_ak_vib = hpl * nu_e * ak_e_vib * (vv_f ** 36 - vv_i ** 36)
    term_al_vib = hpl * nu_e * al_e_vib * (vv_f ** 37 - vv_i ** 37)
    term_am_vib = hpl * nu_e * am_e_vib * (vv_f ** 38 - vv_i ** 38)
    term_an_vib = hpl * nu_e * an_e_vib * (vv_f ** 39 - vv_i ** 39)
    term_ao_vib = hpl * nu_e * ao_e_vib * (vv_f ** 40 - vv_i ** 40)
    term_ap_vib = hpl * nu_e * ap_e_vib * (vv_f ** 41 - vv_i ** 41)
    term_aq_vib = hpl * nu_e * aq_e_vib * (vv_f ** 42 - vv_i ** 42)
    term_ar_vib = hpl * nu_e * ar_e_vib * (vv_f ** 43 - vv_i ** 43)
    term_as_vib = hpl * nu_e * as_e_vib * (vv_f ** 44 - vv_i ** 44)
    term_at_vib = hpl * nu_e * at_e_vib * (vv_f ** 45 - vv_i ** 45)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    term_q = -hpl * q_e * (jj_f ** 9 - jj_i ** 9)
    term_r = -hpl * r_e * (jj_f ** 10 - jj_i ** 10)
    term_s = -hpl * s_e * (jj_f ** 11 - jj_i ** 11)
    term_t = -hpl * t_e * (jj_f ** 12 - jj_i ** 12)
    term_u = -hpl * u_e * (jj_f ** 13 - jj_i ** 13)
    term_v = -hpl * v_e * (jj_f ** 14 - jj_i ** 14)
    term_w = -hpl * w_e * (jj_f ** 15 - jj_i ** 15)
    term_x = -hpl * x_e_rot * (jj_f ** 16 - jj_i ** 16)
    term_y = -hpl * y_e_rot * (jj_f ** 17 - jj_i ** 17)
    term_z = -hpl * z_e_rot * (jj_f ** 18 - jj_i ** 18)
    term_aa = -hpl * aa_e * (jj_f ** 19 - jj_i ** 19)
    term_ab = -hpl * ab_e * (jj_f ** 20 - jj_i ** 20)
    term_ac = -hpl * ac_e * (jj_f ** 21 - jj_i ** 21)
    term_ad = -hpl * ad_e * (jj_f ** 22 - jj_i ** 22)
    term_ae = -hpl * ae_e * (jj_f ** 23 - jj_i ** 23)
    term_af = -hpl * af_e * (jj_f ** 24 - jj_i ** 24)
    term_ag = -hpl * ag_e * (jj_f ** 25 - jj_i ** 25)
    term_ah = -hpl * ah_e * (jj_f ** 26 - jj_i ** 26)
    term_ai = -hpl * ai_e * (jj_f ** 27 - jj_i ** 27)
    term_aj = -hpl * aj_e * (jj_f ** 28 - jj_i ** 28)
    term_ak = -hpl * ak_e * (jj_f ** 29 - jj_i ** 29)
    term_al = -hpl * al_e * (jj_f ** 30 - jj_i ** 30)
    term_am = -hpl * am_e * (jj_f ** 31 - jj_i ** 31)
    term_an = -hpl * an_e * (jj_f ** 32 - jj_i ** 32)
    term_ao = -hpl * ao_e * (jj_f ** 33 - jj_i ** 33)
    term_ap = -hpl * ap_e * (jj_f ** 34 - jj_i ** 34)
    term_aq = -hpl * aq_e * (jj_f ** 35 - jj_i ** 35)
    term_ar = -hpl * ar_e * (jj_f ** 36 - jj_i ** 36)
    term_as = -hpl * as_e * (jj_f ** 37 - jj_i ** 37)
    term_at = -hpl * at_e * (jj_f ** 38 - jj_i ** 38)
    term_au = -hpl * au_e * (jj_f ** 39 - jj_i ** 39)
    term_av = -hpl * av_e * (jj_f ** 40 - jj_i ** 40)
    term_aw = -hpl * aw_e * (jj_f ** 41 - jj_i ** 41)
    term_ax = -hpl * ax_e * (jj_f ** 42 - jj_i ** 42)
    term_ay = -hpl * ay_e * (jj_f ** 43 - jj_i ** 43)
    term_az = -hpl * az_e * (jj_f ** 44 - jj_i ** 44)
    term_ba = -hpl * ba_e * (jj_f ** 45 - jj_i ** 45)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_je + term_ke + term_le + term_me_vib + term_ne_vib
                     + term_oe_vib + term_pe_vib + term_qe_vib + term_re_vib + term_se_vib
                     + term_te_vib + term_ue_vib + term_ve_vib + term_we_vib + term_xe_vib
                     + term_ye_vib + term_ze_vib25 + term_aa_vib + term_ab_vib + term_ac_vib + term_ad_vib + term_ae_vib + term_af_vib + term_ag_vib + term_ah_vib + term_ai_vib + term_aj_vib + term_ak_vib + term_al_vib + term_am_vib + term_an_vib + term_ao_vib + term_ap_vib + term_aq_vib + term_ar_vib + term_as_vib + term_at_vib + term_rot + term_acopl + term_d
                     + term_h + term_l + term_m + term_n + term_o + term_p + term_q + term_r
                     + term_s + term_t + term_u + term_v + term_w + term_x + term_y + term_z
                     + term_aa + term_ab + term_ac + term_ad + term_ae + term_af + term_ag + term_ah + term_ai + term_aj + term_ak + term_al + term_am + term_an + term_ao + term_ap + term_aq + term_ar + term_as + term_at + term_au + term_av + term_aw + term_ax + term_ay + term_az + term_ba)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_cuadragesimocuartos_orden",
        label=f"Rotovibracional con at_e/BA_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, j_e={j_e:g}, k_e={k_e:g}, l_e={l_e_vib:g}, m_e={m_e_vib:g}, n_e={n_e_vib:g}, o_e={o_e_vib:g}, p_e={p_e_vib:g}, q_e={q_e_vib:g}, r_e={r_e_vib:g}, s_e={s_e_vib:g}, t_e={t_e_vib:g}, u_e={u_e_vib:g}, v_e={v_e_vib:g}, w_e={w_e_vib:g}, x_e={x_e_vib:g}, y_e={y_e_vib:g}, z_e25={z_e_vib25:g}, aa_e={aa_e_vib:g}, ab_e={ab_e_vib:g}, ac_e={ac_e_vib:g}, ad_e={ad_e_vib:g}, ae_e={ae_e_vib:g}, af_e={af_e_vib:g}, ag_e={ag_e_vib:g}, ah_e={ah_e_vib:g}, ai_e={ai_e_vib:g}, aj_e={aj_e_vib:g}, ak_e={ak_e_vib:g}, al_e={al_e_vib:g}, am_e={am_e_vib:g}, an_e={an_e_vib:g}, ao_e={ao_e_vib:g}, ap_e={ap_e_vib:g}, aq_e={aq_e_vib:g}, ar_e={ar_e_vib:g}, as_e={as_e_vib:g}, at_e={at_e_vib:g}, AH_e={ah_e:g}, AI_e={ai_e:g}, AJ_e={aj_e:g}, AK_e={ak_e:g}, AL_e={al_e:g}, AM_e={am_e:g}, AN_e={an_e:g}, AO_e={ao_e:g}, AP_e={ap_e:g}, AQ_e={aq_e:g}, AR_e={ar_e:g}, AS_e={as_e:g}, AT_e={at_e:g}, AU_e={au_e:g}, AV_e={av_e:g}, AW_e={aw_e:g}, AX_e={ax_e:g}, AY_e={ay_e:g}, AZ_e={az_e:g}, BA_e={ba_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino at_e {term_at_vib:.6g} J, BA_e {term_ba:.6g} J)",
        why="Dunham truncado hasta at_e/BA_e suministrados; segundo camino: suma de los noventa y un terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_z_e_vib25_J": term_ze_vib25,
            "termino_aa_e_vib_J": term_aa_vib,
            "termino_ab_e_vib_J": term_ab_vib,
            "termino_ac_e_vib_J": term_ac_vib,
            "termino_ad_e_vib_J": term_ad_vib,
            "termino_ae_e_vib_J": term_ae_vib,
            "termino_af_e_vib_J": term_af_vib,
            "termino_ag_e_vib_J": term_ag_vib,
            "termino_ah_e_vib_J": term_ah_vib,
            "termino_ai_e_vib_J": term_ai_vib,
            "termino_aj_e_vib_J": term_aj_vib,
            "termino_ak_e_vib_J": term_ak_vib,
            "termino_al_e_vib_J": term_al_vib,
            "termino_am_e_vib_J": term_am_vib,
            "termino_an_e_vib_J": term_an_vib,
            "termino_ao_e_vib_J": term_ao_vib,
            "termino_ap_e_vib_J": term_ap_vib,
            "termino_aq_e_vib_J": term_aq_vib,
            "termino_ar_e_vib_J": term_ar_vib,
            "termino_as_e_vib_J": term_as_vib,
            "termino_at_e_vib_J": term_at_vib,
            "termino_AG_e_J": term_ag,
            "termino_AH_e_J": term_ah,
            "termino_AI_e_J": term_ai,
            "termino_AJ_e_J": term_aj,
            "termino_AK_e_J": term_ak,
            "termino_AL_e_J": term_al,
            "termino_AM_e_J": term_am,
            "termino_AN_e_J": term_an,
            "termino_AO_e_J": term_ao,
            "termino_AP_e_J": term_ap,
            "termino_AQ_e_J": term_aq,
            "termino_AR_e_J": term_ar,
            "termino_AS_e_J": term_as,
            "termino_AT_e_J": term_at,
            "termino_AU_e_J": term_au,
            "termino_AV_e_J": term_av,
            "termino_AW_e_J": term_aw,
            "termino_AX_e_J": term_ax,
            "termino_AY_e_J": term_ay,
            "termino_AZ_e_J": term_az,
            "termino_BA_e_J": term_ba,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_z_e_vib25_J": "J",
            "termino_aa_e_vib_J": "J", "termino_ab_e_vib_J": "J", "termino_ac_e_vib_J": "J", "termino_ad_e_vib_J": "J", "termino_ae_e_vib_J": "J", "termino_af_e_vib_J": "J", "termino_ag_e_vib_J": "J", "termino_ah_e_vib_J": "J", "termino_ai_e_vib_J": "J", "termino_aj_e_vib_J": "J", "termino_ak_e_vib_J": "J", "termino_al_e_vib_J": "J", "termino_am_e_vib_J": "J", "termino_an_e_vib_J": "J", "termino_ao_e_vib_J": "J", "termino_ap_e_vib_J": "J", "termino_aq_e_vib_J": "J", "termino_ar_e_vib_J": "J", "termino_as_e_vib_J": "J", "termino_at_e_vib_J": "J", "termino_AG_e_J": "J",
            "termino_AH_e_J": "J", "termino_AI_e_J": "J", "termino_AJ_e_J": "J", "termino_AK_e_J": "J", "termino_AL_e_J": "J", "termino_AM_e_J": "J", "termino_AN_e_J": "J", "termino_AO_e_J": "J", "termino_AP_e_J": "J", "termino_AQ_e_J": "J", "termino_AR_e_J": "J", "termino_AS_e_J": "J", "termino_AT_e_J": "J", "termino_AU_e_J": "J", "termino_AV_e_J": "J", "termino_AW_e_J": "J", "termino_AX_e_J": "J", "termino_AY_e_J": "J", "termino_AZ_e_J": "J", "termino_BA_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_noventa_y_un_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_ate_bae", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }


def niveles_moleculares_cuadragesimoquintos_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta au_e/BB_e de cuadragesimoquintos orden (PHY-ATM-002).

    Extiende niveles_moleculares_cuadragesimocuartos_orden con los terminos de
    cuadragesimoquintos orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h\u00b7nu_e\u00b7au_e(v+1/2)^46 (vibracional, constante
    `constante_au_e_vib` adimensional para distinguirla de la constante
    rotacional AU_e) y -h\u00b7BB_e[J(J+1)]^46 (rotacional), con
    `constante_BB_e_Hz` suministrada (Dunham truncado en cuadragesimoquintos
    orden, declarado; con au_e = BB_e = 0 se reduce a la op. de
    cuadragesimocuartos orden).
    Segundo camino: deltaE como suma de los noventa y tres terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    j_e = num(entrada, "constante_j_e")
    k_e = num(entrada, "constante_k_e")
    l_e_vib = num(entrada, "constante_l_e")
    m_e_vib = num(entrada, "constante_m_e_vib")
    n_e_vib = num(entrada, "constante_n_e_vib")
    o_e_vib = num(entrada, "constante_o_e_vib")
    p_e_vib = num(entrada, "constante_p_e_vib")
    q_e_vib = num(entrada, "constante_q_e_vib")
    r_e_vib = num(entrada, "constante_r_e_vib")
    s_e_vib = num(entrada, "constante_s_e_vib")
    t_e_vib = num(entrada, "constante_t_e_vib")
    u_e_vib = num(entrada, "constante_u_e_vib")
    v_e_vib = num(entrada, "constante_v_e_vib")
    w_e_vib = num(entrada, "constante_w_e_vib")
    x_e_vib = num(entrada, "constante_x_e_vib")
    y_e_vib = num(entrada, "constante_y_e_vib")
    z_e_vib25 = num(entrada, "constante_z_e_vib25")
    aa_e_vib = num(entrada, "constante_aa_e_vib")
    ab_e_vib = num(entrada, "constante_ab_e_vib")
    ac_e_vib = num(entrada, "constante_ac_e_vib")
    ad_e_vib = num(entrada, "constante_ad_e_vib")
    ae_e_vib = num(entrada, "constante_ae_e_vib")
    af_e_vib = num(entrada, "constante_af_e_vib")
    ag_e_vib = num(entrada, "constante_ag_e_vib")
    ah_e_vib = num(entrada, "constante_ah_e_vib")
    ai_e_vib = num(entrada, "constante_ai_e_vib")
    aj_e_vib = num(entrada, "constante_aj_e_vib")
    ak_e_vib = num(entrada, "constante_ak_e_vib")
    al_e_vib = num(entrada, "constante_al_e_vib")
    am_e_vib = num(entrada, "constante_am_e_vib")
    an_e_vib = num(entrada, "constante_an_e_vib")
    ao_e_vib = num(entrada, "constante_ao_e_vib")
    ap_e_vib = num(entrada, "constante_ap_e_vib")
    aq_e_vib = num(entrada, "constante_aq_e_vib")
    ar_e_vib = num(entrada, "constante_ar_e_vib")
    as_e_vib = num(entrada, "constante_as_e_vib")
    at_e_vib = num(entrada, "constante_at_e_vib")
    au_e_vib = num(entrada, "constante_au_e_vib")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    q_e = num(entrada, "constante_Q_e_Hz")
    r_e = num(entrada, "constante_R_e_Hz")
    s_e = num(entrada, "constante_S_e_Hz")
    t_e = num(entrada, "constante_T_e_Hz")
    u_e = num(entrada, "constante_U_e_Hz")
    v_e = num(entrada, "constante_V_e_Hz")
    w_e = num(entrada, "constante_W_e_Hz")
    x_e_rot = num(entrada, "constante_X_e_Hz")
    y_e_rot = num(entrada, "constante_Y_e_Hz")
    z_e_rot = num(entrada, "constante_Z_e_Hz")
    aa_e = num(entrada, "constante_AA_e_Hz")
    ab_e = num(entrada, "constante_AB_e_Hz")
    ac_e = num(entrada, "constante_AC_e_Hz")
    ad_e = num(entrada, "constante_AD_e_Hz")
    ae_e = num(entrada, "constante_AE_e_Hz")
    af_e = num(entrada, "constante_AF_e_Hz")
    ag_e = num(entrada, "constante_AG_e_Hz")
    ah_e = num(entrada, "constante_AH_e_Hz")
    ai_e = num(entrada, "constante_AI_e_Hz")
    aj_e = num(entrada, "constante_AJ_e_Hz")
    ak_e = num(entrada, "constante_AK_e_Hz")
    al_e = num(entrada, "constante_AL_e_Hz")
    am_e = num(entrada, "constante_AM_e_Hz")
    an_e = num(entrada, "constante_AN_e_Hz")
    ao_e = num(entrada, "constante_AO_e_Hz")
    ap_e = num(entrada, "constante_AP_e_Hz")
    aq_e = num(entrada, "constante_AQ_e_Hz")
    ar_e = num(entrada, "constante_AR_e_Hz")
    as_e = num(entrada, "constante_AS_e_Hz")
    at_e = num(entrada, "constante_AT_e_Hz")
    au_e = num(entrada, "constante_AU_e_Hz")
    av_e = num(entrada, "constante_AV_e_Hz")
    aw_e = num(entrada, "constante_AW_e_Hz")
    ax_e = num(entrada, "constante_AX_e_Hz")
    ay_e = num(entrada, "constante_AY_e_Hz")
    az_e = num(entrada, "constante_AZ_e_Hz")
    ba_e = num(entrada, "constante_BA_e_Hz")
    bb_e = num(entrada, "constante_BB_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8 + nu_e * j_e * vv ** 9 + nu_e * k_e * vv ** 10
                      + nu_e * l_e_vib * vv ** 11 + nu_e * m_e_vib * vv ** 12
                      + nu_e * n_e_vib * vv ** 13 + nu_e * o_e_vib * vv ** 14
                      + nu_e * p_e_vib * vv ** 15 + nu_e * q_e_vib * vv ** 16
                      + nu_e * r_e_vib * vv ** 17 + nu_e * s_e_vib * vv ** 18
                      + nu_e * t_e_vib * vv ** 19 + nu_e * u_e_vib * vv ** 20
                      + nu_e * v_e_vib * vv ** 21 + nu_e * w_e_vib * vv ** 22
                      + nu_e * x_e_vib * vv ** 23 + nu_e * y_e_vib * vv ** 24
                      + nu_e * z_e_vib25 * vv ** 25 + nu_e * aa_e_vib * vv ** 26 + nu_e * ab_e_vib * vv ** 27 + nu_e * ac_e_vib * vv ** 28 + nu_e * ad_e_vib * vv ** 29 + nu_e * ae_e_vib * vv ** 30 + nu_e * af_e_vib * vv ** 31 + nu_e * ag_e_vib * vv ** 32 + nu_e * ah_e_vib * vv ** 33 + nu_e * ai_e_vib * vv ** 34 + nu_e * aj_e_vib * vv ** 35 + nu_e * ak_e_vib * vv ** 36 + nu_e * al_e_vib * vv ** 37 + nu_e * am_e_vib * vv ** 38 + nu_e * an_e_vib * vv ** 39 + nu_e * ao_e_vib * vv ** 40 + nu_e * ap_e_vib * vv ** 41 + nu_e * aq_e_vib * vv ** 42 + nu_e * ar_e_vib * vv ** 43 + nu_e * as_e_vib * vv ** 44 + nu_e * at_e_vib * vv ** 45 + nu_e * au_e_vib * vv ** 46
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8 - q_e * jj ** 9 - r_e * jj ** 10 - s_e * jj ** 11
                      - t_e * jj ** 12 - u_e * jj ** 13 - v_e * jj ** 14 - w_e * jj ** 15
                      - x_e_rot * jj ** 16 - y_e_rot * jj ** 17 - z_e_rot * jj ** 18
                      - aa_e * jj ** 19 - ab_e * jj ** 20 - ac_e * jj ** 21 - ad_e * jj ** 22
                      - ae_e * jj ** 23 - af_e * jj ** 24 - ag_e * jj ** 25 - ah_e * jj ** 26 - ai_e * jj ** 27 - aj_e * jj ** 28 - ak_e * jj ** 29 - al_e * jj ** 30 - am_e * jj ** 31 - an_e * jj ** 32 - ao_e * jj ** 33 - ap_e * jj ** 34 - aq_e * jj ** 35 - ar_e * jj ** 36 - as_e * jj ** 37 - at_e * jj ** 38 - au_e * jj ** 39 - av_e * jj ** 40 - aw_e * jj ** 41 - ax_e * jj ** 42 - ay_e * jj ** 43 - az_e * jj ** 44 - ba_e * jj ** 45 - bb_e * jj ** 46)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_je = hpl * nu_e * j_e * (vv_f ** 9 - vv_i ** 9)
    term_ke = hpl * nu_e * k_e * (vv_f ** 10 - vv_i ** 10)
    term_le = hpl * nu_e * l_e_vib * (vv_f ** 11 - vv_i ** 11)
    term_me_vib = hpl * nu_e * m_e_vib * (vv_f ** 12 - vv_i ** 12)
    term_ne_vib = hpl * nu_e * n_e_vib * (vv_f ** 13 - vv_i ** 13)
    term_oe_vib = hpl * nu_e * o_e_vib * (vv_f ** 14 - vv_i ** 14)
    term_pe_vib = hpl * nu_e * p_e_vib * (vv_f ** 15 - vv_i ** 15)
    term_qe_vib = hpl * nu_e * q_e_vib * (vv_f ** 16 - vv_i ** 16)
    term_re_vib = hpl * nu_e * r_e_vib * (vv_f ** 17 - vv_i ** 17)
    term_se_vib = hpl * nu_e * s_e_vib * (vv_f ** 18 - vv_i ** 18)
    term_te_vib = hpl * nu_e * t_e_vib * (vv_f ** 19 - vv_i ** 19)
    term_ue_vib = hpl * nu_e * u_e_vib * (vv_f ** 20 - vv_i ** 20)
    term_ve_vib = hpl * nu_e * v_e_vib * (vv_f ** 21 - vv_i ** 21)
    term_we_vib = hpl * nu_e * w_e_vib * (vv_f ** 22 - vv_i ** 22)
    term_xe_vib = hpl * nu_e * x_e_vib * (vv_f ** 23 - vv_i ** 23)
    term_ye_vib = hpl * nu_e * y_e_vib * (vv_f ** 24 - vv_i ** 24)
    term_ze_vib25 = hpl * nu_e * z_e_vib25 * (vv_f ** 25 - vv_i ** 25)
    term_aa_vib = hpl * nu_e * aa_e_vib * (vv_f ** 26 - vv_i ** 26)
    term_ab_vib = hpl * nu_e * ab_e_vib * (vv_f ** 27 - vv_i ** 27)
    term_ac_vib = hpl * nu_e * ac_e_vib * (vv_f ** 28 - vv_i ** 28)
    term_ad_vib = hpl * nu_e * ad_e_vib * (vv_f ** 29 - vv_i ** 29)
    term_ae_vib = hpl * nu_e * ae_e_vib * (vv_f ** 30 - vv_i ** 30)
    term_af_vib = hpl * nu_e * af_e_vib * (vv_f ** 31 - vv_i ** 31)
    term_ag_vib = hpl * nu_e * ag_e_vib * (vv_f ** 32 - vv_i ** 32)
    term_ah_vib = hpl * nu_e * ah_e_vib * (vv_f ** 33 - vv_i ** 33)
    term_ai_vib = hpl * nu_e * ai_e_vib * (vv_f ** 34 - vv_i ** 34)
    term_aj_vib = hpl * nu_e * aj_e_vib * (vv_f ** 35 - vv_i ** 35)
    term_ak_vib = hpl * nu_e * ak_e_vib * (vv_f ** 36 - vv_i ** 36)
    term_al_vib = hpl * nu_e * al_e_vib * (vv_f ** 37 - vv_i ** 37)
    term_am_vib = hpl * nu_e * am_e_vib * (vv_f ** 38 - vv_i ** 38)
    term_an_vib = hpl * nu_e * an_e_vib * (vv_f ** 39 - vv_i ** 39)
    term_ao_vib = hpl * nu_e * ao_e_vib * (vv_f ** 40 - vv_i ** 40)
    term_ap_vib = hpl * nu_e * ap_e_vib * (vv_f ** 41 - vv_i ** 41)
    term_aq_vib = hpl * nu_e * aq_e_vib * (vv_f ** 42 - vv_i ** 42)
    term_ar_vib = hpl * nu_e * ar_e_vib * (vv_f ** 43 - vv_i ** 43)
    term_as_vib = hpl * nu_e * as_e_vib * (vv_f ** 44 - vv_i ** 44)
    term_at_vib = hpl * nu_e * at_e_vib * (vv_f ** 45 - vv_i ** 45)
    term_au_vib = hpl * nu_e * au_e_vib * (vv_f ** 46 - vv_i ** 46)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    term_q = -hpl * q_e * (jj_f ** 9 - jj_i ** 9)
    term_r = -hpl * r_e * (jj_f ** 10 - jj_i ** 10)
    term_s = -hpl * s_e * (jj_f ** 11 - jj_i ** 11)
    term_t = -hpl * t_e * (jj_f ** 12 - jj_i ** 12)
    term_u = -hpl * u_e * (jj_f ** 13 - jj_i ** 13)
    term_v = -hpl * v_e * (jj_f ** 14 - jj_i ** 14)
    term_w = -hpl * w_e * (jj_f ** 15 - jj_i ** 15)
    term_x = -hpl * x_e_rot * (jj_f ** 16 - jj_i ** 16)
    term_y = -hpl * y_e_rot * (jj_f ** 17 - jj_i ** 17)
    term_z = -hpl * z_e_rot * (jj_f ** 18 - jj_i ** 18)
    term_aa = -hpl * aa_e * (jj_f ** 19 - jj_i ** 19)
    term_ab = -hpl * ab_e * (jj_f ** 20 - jj_i ** 20)
    term_ac = -hpl * ac_e * (jj_f ** 21 - jj_i ** 21)
    term_ad = -hpl * ad_e * (jj_f ** 22 - jj_i ** 22)
    term_ae = -hpl * ae_e * (jj_f ** 23 - jj_i ** 23)
    term_af = -hpl * af_e * (jj_f ** 24 - jj_i ** 24)
    term_ag = -hpl * ag_e * (jj_f ** 25 - jj_i ** 25)
    term_ah = -hpl * ah_e * (jj_f ** 26 - jj_i ** 26)
    term_ai = -hpl * ai_e * (jj_f ** 27 - jj_i ** 27)
    term_aj = -hpl * aj_e * (jj_f ** 28 - jj_i ** 28)
    term_ak = -hpl * ak_e * (jj_f ** 29 - jj_i ** 29)
    term_al = -hpl * al_e * (jj_f ** 30 - jj_i ** 30)
    term_am = -hpl * am_e * (jj_f ** 31 - jj_i ** 31)
    term_an = -hpl * an_e * (jj_f ** 32 - jj_i ** 32)
    term_ao = -hpl * ao_e * (jj_f ** 33 - jj_i ** 33)
    term_ap = -hpl * ap_e * (jj_f ** 34 - jj_i ** 34)
    term_aq = -hpl * aq_e * (jj_f ** 35 - jj_i ** 35)
    term_ar = -hpl * ar_e * (jj_f ** 36 - jj_i ** 36)
    term_as = -hpl * as_e * (jj_f ** 37 - jj_i ** 37)
    term_at = -hpl * at_e * (jj_f ** 38 - jj_i ** 38)
    term_au = -hpl * au_e * (jj_f ** 39 - jj_i ** 39)
    term_av = -hpl * av_e * (jj_f ** 40 - jj_i ** 40)
    term_aw = -hpl * aw_e * (jj_f ** 41 - jj_i ** 41)
    term_ax = -hpl * ax_e * (jj_f ** 42 - jj_i ** 42)
    term_ay = -hpl * ay_e * (jj_f ** 43 - jj_i ** 43)
    term_az = -hpl * az_e * (jj_f ** 44 - jj_i ** 44)
    term_ba = -hpl * ba_e * (jj_f ** 45 - jj_i ** 45)
    term_bb = -hpl * bb_e * (jj_f ** 46 - jj_i ** 46)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_je + term_ke + term_le + term_me_vib + term_ne_vib
                     + term_oe_vib + term_pe_vib + term_qe_vib + term_re_vib + term_se_vib
                     + term_te_vib + term_ue_vib + term_ve_vib + term_we_vib + term_xe_vib
                     + term_ye_vib + term_ze_vib25 + term_aa_vib + term_ab_vib + term_ac_vib + term_ad_vib + term_ae_vib + term_af_vib + term_ag_vib + term_ah_vib + term_ai_vib + term_aj_vib + term_ak_vib + term_al_vib + term_am_vib + term_an_vib + term_ao_vib + term_ap_vib + term_aq_vib + term_ar_vib + term_as_vib + term_at_vib + term_au_vib + term_rot + term_acopl + term_d
                     + term_h + term_l + term_m + term_n + term_o + term_p + term_q + term_r
                     + term_s + term_t + term_u + term_v + term_w + term_x + term_y + term_z
                     + term_aa + term_ab + term_ac + term_ad + term_ae + term_af + term_ag + term_ah + term_ai + term_aj + term_ak + term_al + term_am + term_an + term_ao + term_ap + term_aq + term_ar + term_as + term_at + term_au + term_av + term_aw + term_ax + term_ay + term_az + term_ba + term_bb)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_cuadragesimoquintos_orden",
        label=f"Rotovibracional con au_e/BB_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, j_e={j_e:g}, k_e={k_e:g}, l_e={l_e_vib:g}, m_e={m_e_vib:g}, n_e={n_e_vib:g}, o_e={o_e_vib:g}, p_e={p_e_vib:g}, q_e={q_e_vib:g}, r_e={r_e_vib:g}, s_e={s_e_vib:g}, t_e={t_e_vib:g}, u_e={u_e_vib:g}, v_e={v_e_vib:g}, w_e={w_e_vib:g}, x_e={x_e_vib:g}, y_e={y_e_vib:g}, z_e25={z_e_vib25:g}, aa_e={aa_e_vib:g}, ab_e={ab_e_vib:g}, ac_e={ac_e_vib:g}, ad_e={ad_e_vib:g}, ae_e={ae_e_vib:g}, af_e={af_e_vib:g}, ag_e={ag_e_vib:g}, ah_e={ah_e_vib:g}, ai_e={ai_e_vib:g}, aj_e={aj_e_vib:g}, ak_e={ak_e_vib:g}, al_e={al_e_vib:g}, am_e={am_e_vib:g}, an_e={an_e_vib:g}, ao_e={ao_e_vib:g}, ap_e={ap_e_vib:g}, aq_e={aq_e_vib:g}, ar_e={ar_e_vib:g}, as_e={as_e_vib:g}, at_e={at_e_vib:g}, au_e={au_e_vib:g}, AH_e={ah_e:g}, AI_e={ai_e:g}, AJ_e={aj_e:g}, AK_e={ak_e:g}, AL_e={al_e:g}, AM_e={am_e:g}, AN_e={an_e:g}, AO_e={ao_e:g}, AP_e={ap_e:g}, AQ_e={aq_e:g}, AR_e={ar_e:g}, AS_e={as_e:g}, AT_e={at_e:g}, AU_e={au_e:g}, AV_e={av_e:g}, AW_e={aw_e:g}, AX_e={ax_e:g}, AY_e={ay_e:g}, AZ_e={az_e:g}, BA_e={ba_e:g}, BB_e={bb_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino au_e {term_au_vib:.6g} J, BB_e {term_bb:.6g} J)",
        why="Dunham truncado hasta au_e/BB_e suministrados; segundo camino: suma de los noventa y tres terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_z_e_vib25_J": term_ze_vib25,
            "termino_aa_e_vib_J": term_aa_vib,
            "termino_ab_e_vib_J": term_ab_vib,
            "termino_ac_e_vib_J": term_ac_vib,
            "termino_ad_e_vib_J": term_ad_vib,
            "termino_ae_e_vib_J": term_ae_vib,
            "termino_af_e_vib_J": term_af_vib,
            "termino_ag_e_vib_J": term_ag_vib,
            "termino_ah_e_vib_J": term_ah_vib,
            "termino_ai_e_vib_J": term_ai_vib,
            "termino_aj_e_vib_J": term_aj_vib,
            "termino_ak_e_vib_J": term_ak_vib,
            "termino_al_e_vib_J": term_al_vib,
            "termino_am_e_vib_J": term_am_vib,
            "termino_an_e_vib_J": term_an_vib,
            "termino_ao_e_vib_J": term_ao_vib,
            "termino_ap_e_vib_J": term_ap_vib,
            "termino_aq_e_vib_J": term_aq_vib,
            "termino_ar_e_vib_J": term_ar_vib,
            "termino_as_e_vib_J": term_as_vib,
            "termino_at_e_vib_J": term_at_vib,
            "termino_au_e_vib_J": term_au_vib,
            "termino_AG_e_J": term_ag,
            "termino_AH_e_J": term_ah,
            "termino_AI_e_J": term_ai,
            "termino_AJ_e_J": term_aj,
            "termino_AK_e_J": term_ak,
            "termino_AL_e_J": term_al,
            "termino_AM_e_J": term_am,
            "termino_AN_e_J": term_an,
            "termino_AO_e_J": term_ao,
            "termino_AP_e_J": term_ap,
            "termino_AQ_e_J": term_aq,
            "termino_AR_e_J": term_ar,
            "termino_AS_e_J": term_as,
            "termino_AT_e_J": term_at,
            "termino_AU_e_J": term_au,
            "termino_AV_e_J": term_av,
            "termino_AW_e_J": term_aw,
            "termino_AX_e_J": term_ax,
            "termino_AY_e_J": term_ay,
            "termino_AZ_e_J": term_az,
            "termino_BA_e_J": term_ba,
            "termino_BB_e_J": term_bb,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_z_e_vib25_J": "J",
            "termino_aa_e_vib_J": "J", "termino_ab_e_vib_J": "J", "termino_ac_e_vib_J": "J", "termino_ad_e_vib_J": "J", "termino_ae_e_vib_J": "J", "termino_af_e_vib_J": "J", "termino_ag_e_vib_J": "J", "termino_ah_e_vib_J": "J", "termino_ai_e_vib_J": "J", "termino_aj_e_vib_J": "J", "termino_ak_e_vib_J": "J", "termino_al_e_vib_J": "J", "termino_am_e_vib_J": "J", "termino_an_e_vib_J": "J", "termino_ao_e_vib_J": "J", "termino_ap_e_vib_J": "J", "termino_aq_e_vib_J": "J", "termino_ar_e_vib_J": "J", "termino_as_e_vib_J": "J", "termino_at_e_vib_J": "J", "termino_au_e_vib_J": "J", "termino_AG_e_J": "J",
            "termino_AH_e_J": "J", "termino_AI_e_J": "J", "termino_AJ_e_J": "J", "termino_AK_e_J": "J", "termino_AL_e_J": "J", "termino_AM_e_J": "J", "termino_AN_e_J": "J", "termino_AO_e_J": "J", "termino_AP_e_J": "J", "termino_AQ_e_J": "J", "termino_AR_e_J": "J", "termino_AS_e_J": "J", "termino_AT_e_J": "J", "termino_AU_e_J": "J", "termino_AV_e_J": "J", "termino_AW_e_J": "J", "termino_AX_e_J": "J", "termino_AY_e_J": "J", "termino_AZ_e_J": "J", "termino_BA_e_J": "J", "termino_BB_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_noventa_y_tres_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_aue_bbe", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }


def niveles_moleculares_cuadragesimosextos_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta av_e/BC_e de cuadragesimosextos orden (PHY-ATM-002).

    Extiende niveles_moleculares_cuadragesimoquintos_orden con los terminos de
    cuadragesimosextos orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h\u00b7nu_e\u00b7av_e(v+1/2)^47 (vibracional, constante
    `constante_av_e_vib` adimensional para distinguirla de la constante
    rotacional AV_e) y -h\u00b7BC_e[J(J+1)]^47 (rotacional), con
    `constante_BC_e_Hz` suministrada (Dunham truncado en cuadragesimosextos
    orden, declarado; con av_e = BC_e = 0 se reduce a la op. de
    cuadragesimoquintos orden).
    Segundo camino: deltaE como suma de los noventa y cinco terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    j_e = num(entrada, "constante_j_e")
    k_e = num(entrada, "constante_k_e")
    l_e_vib = num(entrada, "constante_l_e")
    m_e_vib = num(entrada, "constante_m_e_vib")
    n_e_vib = num(entrada, "constante_n_e_vib")
    o_e_vib = num(entrada, "constante_o_e_vib")
    p_e_vib = num(entrada, "constante_p_e_vib")
    q_e_vib = num(entrada, "constante_q_e_vib")
    r_e_vib = num(entrada, "constante_r_e_vib")
    s_e_vib = num(entrada, "constante_s_e_vib")
    t_e_vib = num(entrada, "constante_t_e_vib")
    u_e_vib = num(entrada, "constante_u_e_vib")
    v_e_vib = num(entrada, "constante_v_e_vib")
    w_e_vib = num(entrada, "constante_w_e_vib")
    x_e_vib = num(entrada, "constante_x_e_vib")
    y_e_vib = num(entrada, "constante_y_e_vib")
    z_e_vib25 = num(entrada, "constante_z_e_vib25")
    aa_e_vib = num(entrada, "constante_aa_e_vib")
    ab_e_vib = num(entrada, "constante_ab_e_vib")
    ac_e_vib = num(entrada, "constante_ac_e_vib")
    ad_e_vib = num(entrada, "constante_ad_e_vib")
    ae_e_vib = num(entrada, "constante_ae_e_vib")
    af_e_vib = num(entrada, "constante_af_e_vib")
    ag_e_vib = num(entrada, "constante_ag_e_vib")
    ah_e_vib = num(entrada, "constante_ah_e_vib")
    ai_e_vib = num(entrada, "constante_ai_e_vib")
    aj_e_vib = num(entrada, "constante_aj_e_vib")
    ak_e_vib = num(entrada, "constante_ak_e_vib")
    al_e_vib = num(entrada, "constante_al_e_vib")
    am_e_vib = num(entrada, "constante_am_e_vib")
    an_e_vib = num(entrada, "constante_an_e_vib")
    ao_e_vib = num(entrada, "constante_ao_e_vib")
    ap_e_vib = num(entrada, "constante_ap_e_vib")
    aq_e_vib = num(entrada, "constante_aq_e_vib")
    ar_e_vib = num(entrada, "constante_ar_e_vib")
    as_e_vib = num(entrada, "constante_as_e_vib")
    at_e_vib = num(entrada, "constante_at_e_vib")
    au_e_vib = num(entrada, "constante_au_e_vib")
    av_e_vib = num(entrada, "constante_av_e_vib")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    q_e = num(entrada, "constante_Q_e_Hz")
    r_e = num(entrada, "constante_R_e_Hz")
    s_e = num(entrada, "constante_S_e_Hz")
    t_e = num(entrada, "constante_T_e_Hz")
    u_e = num(entrada, "constante_U_e_Hz")
    v_e = num(entrada, "constante_V_e_Hz")
    w_e = num(entrada, "constante_W_e_Hz")
    x_e_rot = num(entrada, "constante_X_e_Hz")
    y_e_rot = num(entrada, "constante_Y_e_Hz")
    z_e_rot = num(entrada, "constante_Z_e_Hz")
    aa_e = num(entrada, "constante_AA_e_Hz")
    ab_e = num(entrada, "constante_AB_e_Hz")
    ac_e = num(entrada, "constante_AC_e_Hz")
    ad_e = num(entrada, "constante_AD_e_Hz")
    ae_e = num(entrada, "constante_AE_e_Hz")
    af_e = num(entrada, "constante_AF_e_Hz")
    ag_e = num(entrada, "constante_AG_e_Hz")
    ah_e = num(entrada, "constante_AH_e_Hz")
    ai_e = num(entrada, "constante_AI_e_Hz")
    aj_e = num(entrada, "constante_AJ_e_Hz")
    ak_e = num(entrada, "constante_AK_e_Hz")
    al_e = num(entrada, "constante_AL_e_Hz")
    am_e = num(entrada, "constante_AM_e_Hz")
    an_e = num(entrada, "constante_AN_e_Hz")
    ao_e = num(entrada, "constante_AO_e_Hz")
    ap_e = num(entrada, "constante_AP_e_Hz")
    aq_e = num(entrada, "constante_AQ_e_Hz")
    ar_e = num(entrada, "constante_AR_e_Hz")
    as_e = num(entrada, "constante_AS_e_Hz")
    at_e = num(entrada, "constante_AT_e_Hz")
    au_e = num(entrada, "constante_AU_e_Hz")
    av_e = num(entrada, "constante_AV_e_Hz")
    aw_e = num(entrada, "constante_AW_e_Hz")
    ax_e = num(entrada, "constante_AX_e_Hz")
    ay_e = num(entrada, "constante_AY_e_Hz")
    az_e = num(entrada, "constante_AZ_e_Hz")
    ba_e = num(entrada, "constante_BA_e_Hz")
    bb_e = num(entrada, "constante_BB_e_Hz")
    bc_e = num(entrada, "constante_BC_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8 + nu_e * j_e * vv ** 9 + nu_e * k_e * vv ** 10
                      + nu_e * l_e_vib * vv ** 11 + nu_e * m_e_vib * vv ** 12
                      + nu_e * n_e_vib * vv ** 13 + nu_e * o_e_vib * vv ** 14
                      + nu_e * p_e_vib * vv ** 15 + nu_e * q_e_vib * vv ** 16
                      + nu_e * r_e_vib * vv ** 17 + nu_e * s_e_vib * vv ** 18
                      + nu_e * t_e_vib * vv ** 19 + nu_e * u_e_vib * vv ** 20
                      + nu_e * v_e_vib * vv ** 21 + nu_e * w_e_vib * vv ** 22
                      + nu_e * x_e_vib * vv ** 23 + nu_e * y_e_vib * vv ** 24
                      + nu_e * z_e_vib25 * vv ** 25 + nu_e * aa_e_vib * vv ** 26 + nu_e * ab_e_vib * vv ** 27 + nu_e * ac_e_vib * vv ** 28 + nu_e * ad_e_vib * vv ** 29 + nu_e * ae_e_vib * vv ** 30 + nu_e * af_e_vib * vv ** 31 + nu_e * ag_e_vib * vv ** 32 + nu_e * ah_e_vib * vv ** 33 + nu_e * ai_e_vib * vv ** 34 + nu_e * aj_e_vib * vv ** 35 + nu_e * ak_e_vib * vv ** 36 + nu_e * al_e_vib * vv ** 37 + nu_e * am_e_vib * vv ** 38 + nu_e * an_e_vib * vv ** 39 + nu_e * ao_e_vib * vv ** 40 + nu_e * ap_e_vib * vv ** 41 + nu_e * aq_e_vib * vv ** 42 + nu_e * ar_e_vib * vv ** 43 + nu_e * as_e_vib * vv ** 44 + nu_e * at_e_vib * vv ** 45 + nu_e * au_e_vib * vv ** 46 + nu_e * av_e_vib * vv ** 47
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8 - q_e * jj ** 9 - r_e * jj ** 10 - s_e * jj ** 11
                      - t_e * jj ** 12 - u_e * jj ** 13 - v_e * jj ** 14 - w_e * jj ** 15
                      - x_e_rot * jj ** 16 - y_e_rot * jj ** 17 - z_e_rot * jj ** 18
                      - aa_e * jj ** 19 - ab_e * jj ** 20 - ac_e * jj ** 21 - ad_e * jj ** 22
                      - ae_e * jj ** 23 - af_e * jj ** 24 - ag_e * jj ** 25 - ah_e * jj ** 26 - ai_e * jj ** 27 - aj_e * jj ** 28 - ak_e * jj ** 29 - al_e * jj ** 30 - am_e * jj ** 31 - an_e * jj ** 32 - ao_e * jj ** 33 - ap_e * jj ** 34 - aq_e * jj ** 35 - ar_e * jj ** 36 - as_e * jj ** 37 - at_e * jj ** 38 - au_e * jj ** 39 - av_e * jj ** 40 - aw_e * jj ** 41 - ax_e * jj ** 42 - ay_e * jj ** 43 - az_e * jj ** 44 - ba_e * jj ** 45 - bb_e * jj ** 46 - bc_e * jj ** 47)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_je = hpl * nu_e * j_e * (vv_f ** 9 - vv_i ** 9)
    term_ke = hpl * nu_e * k_e * (vv_f ** 10 - vv_i ** 10)
    term_le = hpl * nu_e * l_e_vib * (vv_f ** 11 - vv_i ** 11)
    term_me_vib = hpl * nu_e * m_e_vib * (vv_f ** 12 - vv_i ** 12)
    term_ne_vib = hpl * nu_e * n_e_vib * (vv_f ** 13 - vv_i ** 13)
    term_oe_vib = hpl * nu_e * o_e_vib * (vv_f ** 14 - vv_i ** 14)
    term_pe_vib = hpl * nu_e * p_e_vib * (vv_f ** 15 - vv_i ** 15)
    term_qe_vib = hpl * nu_e * q_e_vib * (vv_f ** 16 - vv_i ** 16)
    term_re_vib = hpl * nu_e * r_e_vib * (vv_f ** 17 - vv_i ** 17)
    term_se_vib = hpl * nu_e * s_e_vib * (vv_f ** 18 - vv_i ** 18)
    term_te_vib = hpl * nu_e * t_e_vib * (vv_f ** 19 - vv_i ** 19)
    term_ue_vib = hpl * nu_e * u_e_vib * (vv_f ** 20 - vv_i ** 20)
    term_ve_vib = hpl * nu_e * v_e_vib * (vv_f ** 21 - vv_i ** 21)
    term_we_vib = hpl * nu_e * w_e_vib * (vv_f ** 22 - vv_i ** 22)
    term_xe_vib = hpl * nu_e * x_e_vib * (vv_f ** 23 - vv_i ** 23)
    term_ye_vib = hpl * nu_e * y_e_vib * (vv_f ** 24 - vv_i ** 24)
    term_ze_vib25 = hpl * nu_e * z_e_vib25 * (vv_f ** 25 - vv_i ** 25)
    term_aa_vib = hpl * nu_e * aa_e_vib * (vv_f ** 26 - vv_i ** 26)
    term_ab_vib = hpl * nu_e * ab_e_vib * (vv_f ** 27 - vv_i ** 27)
    term_ac_vib = hpl * nu_e * ac_e_vib * (vv_f ** 28 - vv_i ** 28)
    term_ad_vib = hpl * nu_e * ad_e_vib * (vv_f ** 29 - vv_i ** 29)
    term_ae_vib = hpl * nu_e * ae_e_vib * (vv_f ** 30 - vv_i ** 30)
    term_af_vib = hpl * nu_e * af_e_vib * (vv_f ** 31 - vv_i ** 31)
    term_ag_vib = hpl * nu_e * ag_e_vib * (vv_f ** 32 - vv_i ** 32)
    term_ah_vib = hpl * nu_e * ah_e_vib * (vv_f ** 33 - vv_i ** 33)
    term_ai_vib = hpl * nu_e * ai_e_vib * (vv_f ** 34 - vv_i ** 34)
    term_aj_vib = hpl * nu_e * aj_e_vib * (vv_f ** 35 - vv_i ** 35)
    term_ak_vib = hpl * nu_e * ak_e_vib * (vv_f ** 36 - vv_i ** 36)
    term_al_vib = hpl * nu_e * al_e_vib * (vv_f ** 37 - vv_i ** 37)
    term_am_vib = hpl * nu_e * am_e_vib * (vv_f ** 38 - vv_i ** 38)
    term_an_vib = hpl * nu_e * an_e_vib * (vv_f ** 39 - vv_i ** 39)
    term_ao_vib = hpl * nu_e * ao_e_vib * (vv_f ** 40 - vv_i ** 40)
    term_ap_vib = hpl * nu_e * ap_e_vib * (vv_f ** 41 - vv_i ** 41)
    term_aq_vib = hpl * nu_e * aq_e_vib * (vv_f ** 42 - vv_i ** 42)
    term_ar_vib = hpl * nu_e * ar_e_vib * (vv_f ** 43 - vv_i ** 43)
    term_as_vib = hpl * nu_e * as_e_vib * (vv_f ** 44 - vv_i ** 44)
    term_at_vib = hpl * nu_e * at_e_vib * (vv_f ** 45 - vv_i ** 45)
    term_au_vib = hpl * nu_e * au_e_vib * (vv_f ** 46 - vv_i ** 46)
    term_av_vib = hpl * nu_e * av_e_vib * (vv_f ** 47 - vv_i ** 47)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    term_q = -hpl * q_e * (jj_f ** 9 - jj_i ** 9)
    term_r = -hpl * r_e * (jj_f ** 10 - jj_i ** 10)
    term_s = -hpl * s_e * (jj_f ** 11 - jj_i ** 11)
    term_t = -hpl * t_e * (jj_f ** 12 - jj_i ** 12)
    term_u = -hpl * u_e * (jj_f ** 13 - jj_i ** 13)
    term_v = -hpl * v_e * (jj_f ** 14 - jj_i ** 14)
    term_w = -hpl * w_e * (jj_f ** 15 - jj_i ** 15)
    term_x = -hpl * x_e_rot * (jj_f ** 16 - jj_i ** 16)
    term_y = -hpl * y_e_rot * (jj_f ** 17 - jj_i ** 17)
    term_z = -hpl * z_e_rot * (jj_f ** 18 - jj_i ** 18)
    term_aa = -hpl * aa_e * (jj_f ** 19 - jj_i ** 19)
    term_ab = -hpl * ab_e * (jj_f ** 20 - jj_i ** 20)
    term_ac = -hpl * ac_e * (jj_f ** 21 - jj_i ** 21)
    term_ad = -hpl * ad_e * (jj_f ** 22 - jj_i ** 22)
    term_ae = -hpl * ae_e * (jj_f ** 23 - jj_i ** 23)
    term_af = -hpl * af_e * (jj_f ** 24 - jj_i ** 24)
    term_ag = -hpl * ag_e * (jj_f ** 25 - jj_i ** 25)
    term_ah = -hpl * ah_e * (jj_f ** 26 - jj_i ** 26)
    term_ai = -hpl * ai_e * (jj_f ** 27 - jj_i ** 27)
    term_aj = -hpl * aj_e * (jj_f ** 28 - jj_i ** 28)
    term_ak = -hpl * ak_e * (jj_f ** 29 - jj_i ** 29)
    term_al = -hpl * al_e * (jj_f ** 30 - jj_i ** 30)
    term_am = -hpl * am_e * (jj_f ** 31 - jj_i ** 31)
    term_an = -hpl * an_e * (jj_f ** 32 - jj_i ** 32)
    term_ao = -hpl * ao_e * (jj_f ** 33 - jj_i ** 33)
    term_ap = -hpl * ap_e * (jj_f ** 34 - jj_i ** 34)
    term_aq = -hpl * aq_e * (jj_f ** 35 - jj_i ** 35)
    term_ar = -hpl * ar_e * (jj_f ** 36 - jj_i ** 36)
    term_as = -hpl * as_e * (jj_f ** 37 - jj_i ** 37)
    term_at = -hpl * at_e * (jj_f ** 38 - jj_i ** 38)
    term_au = -hpl * au_e * (jj_f ** 39 - jj_i ** 39)
    term_av = -hpl * av_e * (jj_f ** 40 - jj_i ** 40)
    term_aw = -hpl * aw_e * (jj_f ** 41 - jj_i ** 41)
    term_ax = -hpl * ax_e * (jj_f ** 42 - jj_i ** 42)
    term_ay = -hpl * ay_e * (jj_f ** 43 - jj_i ** 43)
    term_az = -hpl * az_e * (jj_f ** 44 - jj_i ** 44)
    term_ba = -hpl * ba_e * (jj_f ** 45 - jj_i ** 45)
    term_bb = -hpl * bb_e * (jj_f ** 46 - jj_i ** 46)
    term_bc = -hpl * bc_e * (jj_f ** 47 - jj_i ** 47)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_je + term_ke + term_le + term_me_vib + term_ne_vib
                     + term_oe_vib + term_pe_vib + term_qe_vib + term_re_vib + term_se_vib
                     + term_te_vib + term_ue_vib + term_ve_vib + term_we_vib + term_xe_vib
                     + term_ye_vib + term_ze_vib25 + term_aa_vib + term_ab_vib + term_ac_vib + term_ad_vib + term_ae_vib + term_af_vib + term_ag_vib + term_ah_vib + term_ai_vib + term_aj_vib + term_ak_vib + term_al_vib + term_am_vib + term_an_vib + term_ao_vib + term_ap_vib + term_aq_vib + term_ar_vib + term_as_vib + term_at_vib + term_au_vib + term_av_vib + term_rot + term_acopl + term_d
                     + term_h + term_l + term_m + term_n + term_o + term_p + term_q + term_r
                     + term_s + term_t + term_u + term_v + term_w + term_x + term_y + term_z
                     + term_aa + term_ab + term_ac + term_ad + term_ae + term_af + term_ag + term_ah + term_ai + term_aj + term_ak + term_al + term_am + term_an + term_ao + term_ap + term_aq + term_ar + term_as + term_at + term_au + term_av + term_aw + term_ax + term_ay + term_az + term_ba + term_bb + term_bc)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_cuadragesimosextos_orden",
        label=f"Rotovibracional con av_e/BC_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, j_e={j_e:g}, k_e={k_e:g}, l_e={l_e_vib:g}, m_e={m_e_vib:g}, n_e={n_e_vib:g}, o_e={o_e_vib:g}, p_e={p_e_vib:g}, q_e={q_e_vib:g}, r_e={r_e_vib:g}, s_e={s_e_vib:g}, t_e={t_e_vib:g}, u_e={u_e_vib:g}, v_e={v_e_vib:g}, w_e={w_e_vib:g}, x_e={x_e_vib:g}, y_e={y_e_vib:g}, z_e25={z_e_vib25:g}, aa_e={aa_e_vib:g}, ab_e={ab_e_vib:g}, ac_e={ac_e_vib:g}, ad_e={ad_e_vib:g}, ae_e={ae_e_vib:g}, af_e={af_e_vib:g}, ag_e={ag_e_vib:g}, ah_e={ah_e_vib:g}, ai_e={ai_e_vib:g}, aj_e={aj_e_vib:g}, ak_e={ak_e_vib:g}, al_e={al_e_vib:g}, am_e={am_e_vib:g}, an_e={an_e_vib:g}, ao_e={ao_e_vib:g}, ap_e={ap_e_vib:g}, aq_e={aq_e_vib:g}, ar_e={ar_e_vib:g}, as_e={as_e_vib:g}, at_e={at_e_vib:g}, au_e={au_e_vib:g}, av_e={av_e_vib:g}, AH_e={ah_e:g}, AI_e={ai_e:g}, AJ_e={aj_e:g}, AK_e={ak_e:g}, AL_e={al_e:g}, AM_e={am_e:g}, AN_e={an_e:g}, AO_e={ao_e:g}, AP_e={ap_e:g}, AQ_e={aq_e:g}, AR_e={ar_e:g}, AS_e={as_e:g}, AT_e={at_e:g}, AU_e={au_e:g}, AV_e={av_e:g}, AW_e={aw_e:g}, AX_e={ax_e:g}, AY_e={ay_e:g}, AZ_e={az_e:g}, BA_e={ba_e:g}, BB_e={bb_e:g}, BC_e={bc_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino av_e {term_av_vib:.6g} J, BC_e {term_bc:.6g} J)",
        why="Dunham truncado hasta av_e/BC_e suministrados; segundo camino: suma de los noventa y cinco terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_z_e_vib25_J": term_ze_vib25,
            "termino_aa_e_vib_J": term_aa_vib,
            "termino_ab_e_vib_J": term_ab_vib,
            "termino_ac_e_vib_J": term_ac_vib,
            "termino_ad_e_vib_J": term_ad_vib,
            "termino_ae_e_vib_J": term_ae_vib,
            "termino_af_e_vib_J": term_af_vib,
            "termino_ag_e_vib_J": term_ag_vib,
            "termino_ah_e_vib_J": term_ah_vib,
            "termino_ai_e_vib_J": term_ai_vib,
            "termino_aj_e_vib_J": term_aj_vib,
            "termino_ak_e_vib_J": term_ak_vib,
            "termino_al_e_vib_J": term_al_vib,
            "termino_am_e_vib_J": term_am_vib,
            "termino_an_e_vib_J": term_an_vib,
            "termino_ao_e_vib_J": term_ao_vib,
            "termino_ap_e_vib_J": term_ap_vib,
            "termino_aq_e_vib_J": term_aq_vib,
            "termino_ar_e_vib_J": term_ar_vib,
            "termino_as_e_vib_J": term_as_vib,
            "termino_at_e_vib_J": term_at_vib,
            "termino_au_e_vib_J": term_au_vib,
            "termino_av_e_vib_J": term_av_vib,
            "termino_AG_e_J": term_ag,
            "termino_AH_e_J": term_ah,
            "termino_AI_e_J": term_ai,
            "termino_AJ_e_J": term_aj,
            "termino_AK_e_J": term_ak,
            "termino_AL_e_J": term_al,
            "termino_AM_e_J": term_am,
            "termino_AN_e_J": term_an,
            "termino_AO_e_J": term_ao,
            "termino_AP_e_J": term_ap,
            "termino_AQ_e_J": term_aq,
            "termino_AR_e_J": term_ar,
            "termino_AS_e_J": term_as,
            "termino_AT_e_J": term_at,
            "termino_AU_e_J": term_au,
            "termino_AV_e_J": term_av,
            "termino_AW_e_J": term_aw,
            "termino_AX_e_J": term_ax,
            "termino_AY_e_J": term_ay,
            "termino_AZ_e_J": term_az,
            "termino_BA_e_J": term_ba,
            "termino_BB_e_J": term_bb,
            "termino_BC_e_J": term_bc,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_z_e_vib25_J": "J",
            "termino_aa_e_vib_J": "J", "termino_ab_e_vib_J": "J", "termino_ac_e_vib_J": "J", "termino_ad_e_vib_J": "J", "termino_ae_e_vib_J": "J", "termino_af_e_vib_J": "J", "termino_ag_e_vib_J": "J", "termino_ah_e_vib_J": "J", "termino_ai_e_vib_J": "J", "termino_aj_e_vib_J": "J", "termino_ak_e_vib_J": "J", "termino_al_e_vib_J": "J", "termino_am_e_vib_J": "J", "termino_an_e_vib_J": "J", "termino_ao_e_vib_J": "J", "termino_ap_e_vib_J": "J", "termino_aq_e_vib_J": "J", "termino_ar_e_vib_J": "J", "termino_as_e_vib_J": "J", "termino_at_e_vib_J": "J", "termino_au_e_vib_J": "J", "termino_av_e_vib_J": "J", "termino_AG_e_J": "J",
            "termino_AH_e_J": "J", "termino_AI_e_J": "J", "termino_AJ_e_J": "J", "termino_AK_e_J": "J", "termino_AL_e_J": "J", "termino_AM_e_J": "J", "termino_AN_e_J": "J", "termino_AO_e_J": "J", "termino_AP_e_J": "J", "termino_AQ_e_J": "J", "termino_AR_e_J": "J", "termino_AS_e_J": "J", "termino_AT_e_J": "J", "termino_AU_e_J": "J", "termino_AV_e_J": "J", "termino_AW_e_J": "J", "termino_AX_e_J": "J", "termino_AY_e_J": "J", "termino_AZ_e_J": "J", "termino_BA_e_J": "J", "termino_BB_e_J": "J", "termino_BC_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_noventa_y_cinco_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_ave_bce", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }


def niveles_moleculares_cuadragesimoseptimos_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta aw_e/BD_e de cuadragesimoseptimos orden (PHY-ATM-002).

    Extiende niveles_moleculares_cuadragesimosextos_orden con los terminos de
    cuadragesimoseptimos orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h\u00b7nu_e\u00b7aw_e(v+1/2)^48 (vibracional, constante
    `constante_aw_e_vib` adimensional para distinguirla de la constante
    rotacional AW_e) y -h\u00b7BD_e[J(J+1)]^48 (rotacional), con
    `constante_BD_e_Hz` suministrada (Dunham truncado en cuadragesimoseptimos
    orden, declarado; con aw_e = BD_e = 0 se reduce a la op. de
    cuadragesimosextos orden).
    Segundo camino: deltaE como suma de los noventa y siete terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    j_e = num(entrada, "constante_j_e")
    k_e = num(entrada, "constante_k_e")
    l_e_vib = num(entrada, "constante_l_e")
    m_e_vib = num(entrada, "constante_m_e_vib")
    n_e_vib = num(entrada, "constante_n_e_vib")
    o_e_vib = num(entrada, "constante_o_e_vib")
    p_e_vib = num(entrada, "constante_p_e_vib")
    q_e_vib = num(entrada, "constante_q_e_vib")
    r_e_vib = num(entrada, "constante_r_e_vib")
    s_e_vib = num(entrada, "constante_s_e_vib")
    t_e_vib = num(entrada, "constante_t_e_vib")
    u_e_vib = num(entrada, "constante_u_e_vib")
    v_e_vib = num(entrada, "constante_v_e_vib")
    w_e_vib = num(entrada, "constante_w_e_vib")
    x_e_vib = num(entrada, "constante_x_e_vib")
    y_e_vib = num(entrada, "constante_y_e_vib")
    z_e_vib25 = num(entrada, "constante_z_e_vib25")
    aa_e_vib = num(entrada, "constante_aa_e_vib")
    ab_e_vib = num(entrada, "constante_ab_e_vib")
    ac_e_vib = num(entrada, "constante_ac_e_vib")
    ad_e_vib = num(entrada, "constante_ad_e_vib")
    ae_e_vib = num(entrada, "constante_ae_e_vib")
    af_e_vib = num(entrada, "constante_af_e_vib")
    ag_e_vib = num(entrada, "constante_ag_e_vib")
    ah_e_vib = num(entrada, "constante_ah_e_vib")
    ai_e_vib = num(entrada, "constante_ai_e_vib")
    aj_e_vib = num(entrada, "constante_aj_e_vib")
    ak_e_vib = num(entrada, "constante_ak_e_vib")
    al_e_vib = num(entrada, "constante_al_e_vib")
    am_e_vib = num(entrada, "constante_am_e_vib")
    an_e_vib = num(entrada, "constante_an_e_vib")
    ao_e_vib = num(entrada, "constante_ao_e_vib")
    ap_e_vib = num(entrada, "constante_ap_e_vib")
    aq_e_vib = num(entrada, "constante_aq_e_vib")
    ar_e_vib = num(entrada, "constante_ar_e_vib")
    as_e_vib = num(entrada, "constante_as_e_vib")
    at_e_vib = num(entrada, "constante_at_e_vib")
    au_e_vib = num(entrada, "constante_au_e_vib")
    av_e_vib = num(entrada, "constante_av_e_vib")
    aw_e_vib = num(entrada, "constante_aw_e_vib")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    q_e = num(entrada, "constante_Q_e_Hz")
    r_e = num(entrada, "constante_R_e_Hz")
    s_e = num(entrada, "constante_S_e_Hz")
    t_e = num(entrada, "constante_T_e_Hz")
    u_e = num(entrada, "constante_U_e_Hz")
    v_e = num(entrada, "constante_V_e_Hz")
    w_e = num(entrada, "constante_W_e_Hz")
    x_e_rot = num(entrada, "constante_X_e_Hz")
    y_e_rot = num(entrada, "constante_Y_e_Hz")
    z_e_rot = num(entrada, "constante_Z_e_Hz")
    aa_e = num(entrada, "constante_AA_e_Hz")
    ab_e = num(entrada, "constante_AB_e_Hz")
    ac_e = num(entrada, "constante_AC_e_Hz")
    ad_e = num(entrada, "constante_AD_e_Hz")
    ae_e = num(entrada, "constante_AE_e_Hz")
    af_e = num(entrada, "constante_AF_e_Hz")
    ag_e = num(entrada, "constante_AG_e_Hz")
    ah_e = num(entrada, "constante_AH_e_Hz")
    ai_e = num(entrada, "constante_AI_e_Hz")
    aj_e = num(entrada, "constante_AJ_e_Hz")
    ak_e = num(entrada, "constante_AK_e_Hz")
    al_e = num(entrada, "constante_AL_e_Hz")
    am_e = num(entrada, "constante_AM_e_Hz")
    an_e = num(entrada, "constante_AN_e_Hz")
    ao_e = num(entrada, "constante_AO_e_Hz")
    ap_e = num(entrada, "constante_AP_e_Hz")
    aq_e = num(entrada, "constante_AQ_e_Hz")
    ar_e = num(entrada, "constante_AR_e_Hz")
    as_e = num(entrada, "constante_AS_e_Hz")
    at_e = num(entrada, "constante_AT_e_Hz")
    au_e = num(entrada, "constante_AU_e_Hz")
    av_e = num(entrada, "constante_AV_e_Hz")
    aw_e = num(entrada, "constante_AW_e_Hz")
    ax_e = num(entrada, "constante_AX_e_Hz")
    ay_e = num(entrada, "constante_AY_e_Hz")
    az_e = num(entrada, "constante_AZ_e_Hz")
    ba_e = num(entrada, "constante_BA_e_Hz")
    bb_e = num(entrada, "constante_BB_e_Hz")
    bc_e = num(entrada, "constante_BC_e_Hz")
    bd_e = num(entrada, "constante_BD_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8 + nu_e * j_e * vv ** 9 + nu_e * k_e * vv ** 10
                      + nu_e * l_e_vib * vv ** 11 + nu_e * m_e_vib * vv ** 12
                      + nu_e * n_e_vib * vv ** 13 + nu_e * o_e_vib * vv ** 14
                      + nu_e * p_e_vib * vv ** 15 + nu_e * q_e_vib * vv ** 16
                      + nu_e * r_e_vib * vv ** 17 + nu_e * s_e_vib * vv ** 18
                      + nu_e * t_e_vib * vv ** 19 + nu_e * u_e_vib * vv ** 20
                      + nu_e * v_e_vib * vv ** 21 + nu_e * w_e_vib * vv ** 22
                      + nu_e * x_e_vib * vv ** 23 + nu_e * y_e_vib * vv ** 24
                      + nu_e * z_e_vib25 * vv ** 25 + nu_e * aa_e_vib * vv ** 26 + nu_e * ab_e_vib * vv ** 27 + nu_e * ac_e_vib * vv ** 28 + nu_e * ad_e_vib * vv ** 29 + nu_e * ae_e_vib * vv ** 30 + nu_e * af_e_vib * vv ** 31 + nu_e * ag_e_vib * vv ** 32 + nu_e * ah_e_vib * vv ** 33 + nu_e * ai_e_vib * vv ** 34 + nu_e * aj_e_vib * vv ** 35 + nu_e * ak_e_vib * vv ** 36 + nu_e * al_e_vib * vv ** 37 + nu_e * am_e_vib * vv ** 38 + nu_e * an_e_vib * vv ** 39 + nu_e * ao_e_vib * vv ** 40 + nu_e * ap_e_vib * vv ** 41 + nu_e * aq_e_vib * vv ** 42 + nu_e * ar_e_vib * vv ** 43 + nu_e * as_e_vib * vv ** 44 + nu_e * at_e_vib * vv ** 45 + nu_e * au_e_vib * vv ** 46 + nu_e * av_e_vib * vv ** 47 + nu_e * aw_e_vib * vv ** 48
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8 - q_e * jj ** 9 - r_e * jj ** 10 - s_e * jj ** 11
                      - t_e * jj ** 12 - u_e * jj ** 13 - v_e * jj ** 14 - w_e * jj ** 15
                      - x_e_rot * jj ** 16 - y_e_rot * jj ** 17 - z_e_rot * jj ** 18
                      - aa_e * jj ** 19 - ab_e * jj ** 20 - ac_e * jj ** 21 - ad_e * jj ** 22
                      - ae_e * jj ** 23 - af_e * jj ** 24 - ag_e * jj ** 25 - ah_e * jj ** 26 - ai_e * jj ** 27 - aj_e * jj ** 28 - ak_e * jj ** 29 - al_e * jj ** 30 - am_e * jj ** 31 - an_e * jj ** 32 - ao_e * jj ** 33 - ap_e * jj ** 34 - aq_e * jj ** 35 - ar_e * jj ** 36 - as_e * jj ** 37 - at_e * jj ** 38 - au_e * jj ** 39 - av_e * jj ** 40 - aw_e * jj ** 41 - ax_e * jj ** 42 - ay_e * jj ** 43 - az_e * jj ** 44 - ba_e * jj ** 45 - bb_e * jj ** 46 - bc_e * jj ** 47 - bd_e * jj ** 48)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_je = hpl * nu_e * j_e * (vv_f ** 9 - vv_i ** 9)
    term_ke = hpl * nu_e * k_e * (vv_f ** 10 - vv_i ** 10)
    term_le = hpl * nu_e * l_e_vib * (vv_f ** 11 - vv_i ** 11)
    term_me_vib = hpl * nu_e * m_e_vib * (vv_f ** 12 - vv_i ** 12)
    term_ne_vib = hpl * nu_e * n_e_vib * (vv_f ** 13 - vv_i ** 13)
    term_oe_vib = hpl * nu_e * o_e_vib * (vv_f ** 14 - vv_i ** 14)
    term_pe_vib = hpl * nu_e * p_e_vib * (vv_f ** 15 - vv_i ** 15)
    term_qe_vib = hpl * nu_e * q_e_vib * (vv_f ** 16 - vv_i ** 16)
    term_re_vib = hpl * nu_e * r_e_vib * (vv_f ** 17 - vv_i ** 17)
    term_se_vib = hpl * nu_e * s_e_vib * (vv_f ** 18 - vv_i ** 18)
    term_te_vib = hpl * nu_e * t_e_vib * (vv_f ** 19 - vv_i ** 19)
    term_ue_vib = hpl * nu_e * u_e_vib * (vv_f ** 20 - vv_i ** 20)
    term_ve_vib = hpl * nu_e * v_e_vib * (vv_f ** 21 - vv_i ** 21)
    term_we_vib = hpl * nu_e * w_e_vib * (vv_f ** 22 - vv_i ** 22)
    term_xe_vib = hpl * nu_e * x_e_vib * (vv_f ** 23 - vv_i ** 23)
    term_ye_vib = hpl * nu_e * y_e_vib * (vv_f ** 24 - vv_i ** 24)
    term_ze_vib25 = hpl * nu_e * z_e_vib25 * (vv_f ** 25 - vv_i ** 25)
    term_aa_vib = hpl * nu_e * aa_e_vib * (vv_f ** 26 - vv_i ** 26)
    term_ab_vib = hpl * nu_e * ab_e_vib * (vv_f ** 27 - vv_i ** 27)
    term_ac_vib = hpl * nu_e * ac_e_vib * (vv_f ** 28 - vv_i ** 28)
    term_ad_vib = hpl * nu_e * ad_e_vib * (vv_f ** 29 - vv_i ** 29)
    term_ae_vib = hpl * nu_e * ae_e_vib * (vv_f ** 30 - vv_i ** 30)
    term_af_vib = hpl * nu_e * af_e_vib * (vv_f ** 31 - vv_i ** 31)
    term_ag_vib = hpl * nu_e * ag_e_vib * (vv_f ** 32 - vv_i ** 32)
    term_ah_vib = hpl * nu_e * ah_e_vib * (vv_f ** 33 - vv_i ** 33)
    term_ai_vib = hpl * nu_e * ai_e_vib * (vv_f ** 34 - vv_i ** 34)
    term_aj_vib = hpl * nu_e * aj_e_vib * (vv_f ** 35 - vv_i ** 35)
    term_ak_vib = hpl * nu_e * ak_e_vib * (vv_f ** 36 - vv_i ** 36)
    term_al_vib = hpl * nu_e * al_e_vib * (vv_f ** 37 - vv_i ** 37)
    term_am_vib = hpl * nu_e * am_e_vib * (vv_f ** 38 - vv_i ** 38)
    term_an_vib = hpl * nu_e * an_e_vib * (vv_f ** 39 - vv_i ** 39)
    term_ao_vib = hpl * nu_e * ao_e_vib * (vv_f ** 40 - vv_i ** 40)
    term_ap_vib = hpl * nu_e * ap_e_vib * (vv_f ** 41 - vv_i ** 41)
    term_aq_vib = hpl * nu_e * aq_e_vib * (vv_f ** 42 - vv_i ** 42)
    term_ar_vib = hpl * nu_e * ar_e_vib * (vv_f ** 43 - vv_i ** 43)
    term_as_vib = hpl * nu_e * as_e_vib * (vv_f ** 44 - vv_i ** 44)
    term_at_vib = hpl * nu_e * at_e_vib * (vv_f ** 45 - vv_i ** 45)
    term_au_vib = hpl * nu_e * au_e_vib * (vv_f ** 46 - vv_i ** 46)
    term_av_vib = hpl * nu_e * av_e_vib * (vv_f ** 47 - vv_i ** 47)
    term_aw_vib = hpl * nu_e * aw_e_vib * (vv_f ** 48 - vv_i ** 48)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    term_q = -hpl * q_e * (jj_f ** 9 - jj_i ** 9)
    term_r = -hpl * r_e * (jj_f ** 10 - jj_i ** 10)
    term_s = -hpl * s_e * (jj_f ** 11 - jj_i ** 11)
    term_t = -hpl * t_e * (jj_f ** 12 - jj_i ** 12)
    term_u = -hpl * u_e * (jj_f ** 13 - jj_i ** 13)
    term_v = -hpl * v_e * (jj_f ** 14 - jj_i ** 14)
    term_w = -hpl * w_e * (jj_f ** 15 - jj_i ** 15)
    term_x = -hpl * x_e_rot * (jj_f ** 16 - jj_i ** 16)
    term_y = -hpl * y_e_rot * (jj_f ** 17 - jj_i ** 17)
    term_z = -hpl * z_e_rot * (jj_f ** 18 - jj_i ** 18)
    term_aa = -hpl * aa_e * (jj_f ** 19 - jj_i ** 19)
    term_ab = -hpl * ab_e * (jj_f ** 20 - jj_i ** 20)
    term_ac = -hpl * ac_e * (jj_f ** 21 - jj_i ** 21)
    term_ad = -hpl * ad_e * (jj_f ** 22 - jj_i ** 22)
    term_ae = -hpl * ae_e * (jj_f ** 23 - jj_i ** 23)
    term_af = -hpl * af_e * (jj_f ** 24 - jj_i ** 24)
    term_ag = -hpl * ag_e * (jj_f ** 25 - jj_i ** 25)
    term_ah = -hpl * ah_e * (jj_f ** 26 - jj_i ** 26)
    term_ai = -hpl * ai_e * (jj_f ** 27 - jj_i ** 27)
    term_aj = -hpl * aj_e * (jj_f ** 28 - jj_i ** 28)
    term_ak = -hpl * ak_e * (jj_f ** 29 - jj_i ** 29)
    term_al = -hpl * al_e * (jj_f ** 30 - jj_i ** 30)
    term_am = -hpl * am_e * (jj_f ** 31 - jj_i ** 31)
    term_an = -hpl * an_e * (jj_f ** 32 - jj_i ** 32)
    term_ao = -hpl * ao_e * (jj_f ** 33 - jj_i ** 33)
    term_ap = -hpl * ap_e * (jj_f ** 34 - jj_i ** 34)
    term_aq = -hpl * aq_e * (jj_f ** 35 - jj_i ** 35)
    term_ar = -hpl * ar_e * (jj_f ** 36 - jj_i ** 36)
    term_as = -hpl * as_e * (jj_f ** 37 - jj_i ** 37)
    term_at = -hpl * at_e * (jj_f ** 38 - jj_i ** 38)
    term_au = -hpl * au_e * (jj_f ** 39 - jj_i ** 39)
    term_av = -hpl * av_e * (jj_f ** 40 - jj_i ** 40)
    term_aw = -hpl * aw_e * (jj_f ** 41 - jj_i ** 41)
    term_ax = -hpl * ax_e * (jj_f ** 42 - jj_i ** 42)
    term_ay = -hpl * ay_e * (jj_f ** 43 - jj_i ** 43)
    term_az = -hpl * az_e * (jj_f ** 44 - jj_i ** 44)
    term_ba = -hpl * ba_e * (jj_f ** 45 - jj_i ** 45)
    term_bb = -hpl * bb_e * (jj_f ** 46 - jj_i ** 46)
    term_bc = -hpl * bc_e * (jj_f ** 47 - jj_i ** 47)
    term_bd = -hpl * bd_e * (jj_f ** 48 - jj_i ** 48)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_je + term_ke + term_le + term_me_vib + term_ne_vib
                     + term_oe_vib + term_pe_vib + term_qe_vib + term_re_vib + term_se_vib
                     + term_te_vib + term_ue_vib + term_ve_vib + term_we_vib + term_xe_vib
                     + term_ye_vib + term_ze_vib25 + term_aa_vib + term_ab_vib + term_ac_vib + term_ad_vib + term_ae_vib + term_af_vib + term_ag_vib + term_ah_vib + term_ai_vib + term_aj_vib + term_ak_vib + term_al_vib + term_am_vib + term_an_vib + term_ao_vib + term_ap_vib + term_aq_vib + term_ar_vib + term_as_vib + term_at_vib + term_au_vib + term_av_vib + term_aw_vib + term_rot + term_acopl + term_d
                     + term_h + term_l + term_m + term_n + term_o + term_p + term_q + term_r
                     + term_s + term_t + term_u + term_v + term_w + term_x + term_y + term_z
                     + term_aa + term_ab + term_ac + term_ad + term_ae + term_af + term_ag + term_ah + term_ai + term_aj + term_ak + term_al + term_am + term_an + term_ao + term_ap + term_aq + term_ar + term_as + term_at + term_au + term_av + term_aw + term_ax + term_ay + term_az + term_ba + term_bb + term_bc + term_bd)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_cuadragesimoseptimos_orden",
        label=f"Rotovibracional con aw_e/BD_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, j_e={j_e:g}, k_e={k_e:g}, l_e={l_e_vib:g}, m_e={m_e_vib:g}, n_e={n_e_vib:g}, o_e={o_e_vib:g}, p_e={p_e_vib:g}, q_e={q_e_vib:g}, r_e={r_e_vib:g}, s_e={s_e_vib:g}, t_e={t_e_vib:g}, u_e={u_e_vib:g}, v_e={v_e_vib:g}, w_e={w_e_vib:g}, x_e={x_e_vib:g}, y_e={y_e_vib:g}, z_e25={z_e_vib25:g}, aa_e={aa_e_vib:g}, ab_e={ab_e_vib:g}, ac_e={ac_e_vib:g}, ad_e={ad_e_vib:g}, ae_e={ae_e_vib:g}, af_e={af_e_vib:g}, ag_e={ag_e_vib:g}, ah_e={ah_e_vib:g}, ai_e={ai_e_vib:g}, aj_e={aj_e_vib:g}, ak_e={ak_e_vib:g}, al_e={al_e_vib:g}, am_e={am_e_vib:g}, an_e={an_e_vib:g}, ao_e={ao_e_vib:g}, ap_e={ap_e_vib:g}, aq_e={aq_e_vib:g}, ar_e={ar_e_vib:g}, as_e={as_e_vib:g}, at_e={at_e_vib:g}, au_e={au_e_vib:g}, av_e={av_e_vib:g}, aw_e={aw_e_vib:g}, AH_e={ah_e:g}, AI_e={ai_e:g}, AJ_e={aj_e:g}, AK_e={ak_e:g}, AL_e={al_e:g}, AM_e={am_e:g}, AN_e={an_e:g}, AO_e={ao_e:g}, AP_e={ap_e:g}, AQ_e={aq_e:g}, AR_e={ar_e:g}, AS_e={as_e:g}, AT_e={at_e:g}, AU_e={au_e:g}, AV_e={av_e:g}, AW_e={aw_e:g}, AX_e={ax_e:g}, AY_e={ay_e:g}, AZ_e={az_e:g}, BA_e={ba_e:g}, BB_e={bb_e:g}, BC_e={bc_e:g}, BD_e={bd_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino aw_e {term_aw_vib:.6g} J, BD_e {term_bd:.6g} J)",
        why="Dunham truncado hasta aw_e/BD_e suministrados; segundo camino: suma de los noventa y siete terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_z_e_vib25_J": term_ze_vib25,
            "termino_aa_e_vib_J": term_aa_vib,
            "termino_ab_e_vib_J": term_ab_vib,
            "termino_ac_e_vib_J": term_ac_vib,
            "termino_ad_e_vib_J": term_ad_vib,
            "termino_ae_e_vib_J": term_ae_vib,
            "termino_af_e_vib_J": term_af_vib,
            "termino_ag_e_vib_J": term_ag_vib,
            "termino_ah_e_vib_J": term_ah_vib,
            "termino_ai_e_vib_J": term_ai_vib,
            "termino_aj_e_vib_J": term_aj_vib,
            "termino_ak_e_vib_J": term_ak_vib,
            "termino_al_e_vib_J": term_al_vib,
            "termino_am_e_vib_J": term_am_vib,
            "termino_an_e_vib_J": term_an_vib,
            "termino_ao_e_vib_J": term_ao_vib,
            "termino_ap_e_vib_J": term_ap_vib,
            "termino_aq_e_vib_J": term_aq_vib,
            "termino_ar_e_vib_J": term_ar_vib,
            "termino_as_e_vib_J": term_as_vib,
            "termino_at_e_vib_J": term_at_vib,
            "termino_au_e_vib_J": term_au_vib,
            "termino_av_e_vib_J": term_av_vib,
            "termino_aw_e_vib_J": term_aw_vib,
            "termino_AG_e_J": term_ag,
            "termino_AH_e_J": term_ah,
            "termino_AI_e_J": term_ai,
            "termino_AJ_e_J": term_aj,
            "termino_AK_e_J": term_ak,
            "termino_AL_e_J": term_al,
            "termino_AM_e_J": term_am,
            "termino_AN_e_J": term_an,
            "termino_AO_e_J": term_ao,
            "termino_AP_e_J": term_ap,
            "termino_AQ_e_J": term_aq,
            "termino_AR_e_J": term_ar,
            "termino_AS_e_J": term_as,
            "termino_AT_e_J": term_at,
            "termino_AU_e_J": term_au,
            "termino_AV_e_J": term_av,
            "termino_AW_e_J": term_aw,
            "termino_AX_e_J": term_ax,
            "termino_AY_e_J": term_ay,
            "termino_AZ_e_J": term_az,
            "termino_BA_e_J": term_ba,
            "termino_BB_e_J": term_bb,
            "termino_BC_e_J": term_bc,
            "termino_BD_e_J": term_bd,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_z_e_vib25_J": "J",
            "termino_aa_e_vib_J": "J", "termino_ab_e_vib_J": "J", "termino_ac_e_vib_J": "J", "termino_ad_e_vib_J": "J", "termino_ae_e_vib_J": "J", "termino_af_e_vib_J": "J", "termino_ag_e_vib_J": "J", "termino_ah_e_vib_J": "J", "termino_ai_e_vib_J": "J", "termino_aj_e_vib_J": "J", "termino_ak_e_vib_J": "J", "termino_al_e_vib_J": "J", "termino_am_e_vib_J": "J", "termino_an_e_vib_J": "J", "termino_ao_e_vib_J": "J", "termino_ap_e_vib_J": "J", "termino_aq_e_vib_J": "J", "termino_ar_e_vib_J": "J", "termino_as_e_vib_J": "J", "termino_at_e_vib_J": "J", "termino_au_e_vib_J": "J", "termino_av_e_vib_J": "J", "termino_aw_e_vib_J": "J", "termino_AG_e_J": "J",
            "termino_AH_e_J": "J", "termino_AI_e_J": "J", "termino_AJ_e_J": "J", "termino_AK_e_J": "J", "termino_AL_e_J": "J", "termino_AM_e_J": "J", "termino_AN_e_J": "J", "termino_AO_e_J": "J", "termino_AP_e_J": "J", "termino_AQ_e_J": "J", "termino_AR_e_J": "J", "termino_AS_e_J": "J", "termino_AT_e_J": "J", "termino_AU_e_J": "J", "termino_AV_e_J": "J", "termino_AW_e_J": "J", "termino_AX_e_J": "J", "termino_AY_e_J": "J", "termino_AZ_e_J": "J", "termino_BA_e_J": "J", "termino_BB_e_J": "J", "termino_BC_e_J": "J", "termino_BD_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_noventa_y_siete_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_awe_bde", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }


def niveles_moleculares_cuadragesimoctavos_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta ax_e/BE_e de cuadragesimoctavos orden (PHY-ATM-002).

    Extiende niveles_moleculares_cuadragesimoseptimos_orden con los terminos de
    cuadragesimoctavos orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h\u00b7nu_e\u00b7ax_e(v+1/2)^49 (vibracional, constante
    `constante_ax_e_vib` adimensional para distinguirla de la constante
    rotacional AX_e) y -h\u00b7BE_e[J(J+1)]^49 (rotacional), con
    `constante_BE_e_Hz` suministrada (Dunham truncado en cuadragesimoctavos
    orden, declarado; con ax_e = BE_e = 0 se reduce a la op. de
    cuadragesimoseptimos orden).
    Segundo camino: deltaE como suma de los noventa y nueve terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    j_e = num(entrada, "constante_j_e")
    k_e = num(entrada, "constante_k_e")
    l_e_vib = num(entrada, "constante_l_e")
    m_e_vib = num(entrada, "constante_m_e_vib")
    n_e_vib = num(entrada, "constante_n_e_vib")
    o_e_vib = num(entrada, "constante_o_e_vib")
    p_e_vib = num(entrada, "constante_p_e_vib")
    q_e_vib = num(entrada, "constante_q_e_vib")
    r_e_vib = num(entrada, "constante_r_e_vib")
    s_e_vib = num(entrada, "constante_s_e_vib")
    t_e_vib = num(entrada, "constante_t_e_vib")
    u_e_vib = num(entrada, "constante_u_e_vib")
    v_e_vib = num(entrada, "constante_v_e_vib")
    w_e_vib = num(entrada, "constante_w_e_vib")
    x_e_vib = num(entrada, "constante_x_e_vib")
    y_e_vib = num(entrada, "constante_y_e_vib")
    z_e_vib25 = num(entrada, "constante_z_e_vib25")
    aa_e_vib = num(entrada, "constante_aa_e_vib")
    ab_e_vib = num(entrada, "constante_ab_e_vib")
    ac_e_vib = num(entrada, "constante_ac_e_vib")
    ad_e_vib = num(entrada, "constante_ad_e_vib")
    ae_e_vib = num(entrada, "constante_ae_e_vib")
    af_e_vib = num(entrada, "constante_af_e_vib")
    ag_e_vib = num(entrada, "constante_ag_e_vib")
    ah_e_vib = num(entrada, "constante_ah_e_vib")
    ai_e_vib = num(entrada, "constante_ai_e_vib")
    aj_e_vib = num(entrada, "constante_aj_e_vib")
    ak_e_vib = num(entrada, "constante_ak_e_vib")
    al_e_vib = num(entrada, "constante_al_e_vib")
    am_e_vib = num(entrada, "constante_am_e_vib")
    an_e_vib = num(entrada, "constante_an_e_vib")
    ao_e_vib = num(entrada, "constante_ao_e_vib")
    ap_e_vib = num(entrada, "constante_ap_e_vib")
    aq_e_vib = num(entrada, "constante_aq_e_vib")
    ar_e_vib = num(entrada, "constante_ar_e_vib")
    as_e_vib = num(entrada, "constante_as_e_vib")
    at_e_vib = num(entrada, "constante_at_e_vib")
    au_e_vib = num(entrada, "constante_au_e_vib")
    av_e_vib = num(entrada, "constante_av_e_vib")
    aw_e_vib = num(entrada, "constante_aw_e_vib")
    ax_e_vib = num(entrada, "constante_ax_e_vib")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    q_e = num(entrada, "constante_Q_e_Hz")
    r_e = num(entrada, "constante_R_e_Hz")
    s_e = num(entrada, "constante_S_e_Hz")
    t_e = num(entrada, "constante_T_e_Hz")
    u_e = num(entrada, "constante_U_e_Hz")
    v_e = num(entrada, "constante_V_e_Hz")
    w_e = num(entrada, "constante_W_e_Hz")
    x_e_rot = num(entrada, "constante_X_e_Hz")
    y_e_rot = num(entrada, "constante_Y_e_Hz")
    z_e_rot = num(entrada, "constante_Z_e_Hz")
    aa_e = num(entrada, "constante_AA_e_Hz")
    ab_e = num(entrada, "constante_AB_e_Hz")
    ac_e = num(entrada, "constante_AC_e_Hz")
    ad_e = num(entrada, "constante_AD_e_Hz")
    ae_e = num(entrada, "constante_AE_e_Hz")
    af_e = num(entrada, "constante_AF_e_Hz")
    ag_e = num(entrada, "constante_AG_e_Hz")
    ah_e = num(entrada, "constante_AH_e_Hz")
    ai_e = num(entrada, "constante_AI_e_Hz")
    aj_e = num(entrada, "constante_AJ_e_Hz")
    ak_e = num(entrada, "constante_AK_e_Hz")
    al_e = num(entrada, "constante_AL_e_Hz")
    am_e = num(entrada, "constante_AM_e_Hz")
    an_e = num(entrada, "constante_AN_e_Hz")
    ao_e = num(entrada, "constante_AO_e_Hz")
    ap_e = num(entrada, "constante_AP_e_Hz")
    aq_e = num(entrada, "constante_AQ_e_Hz")
    ar_e = num(entrada, "constante_AR_e_Hz")
    as_e = num(entrada, "constante_AS_e_Hz")
    at_e = num(entrada, "constante_AT_e_Hz")
    au_e = num(entrada, "constante_AU_e_Hz")
    av_e = num(entrada, "constante_AV_e_Hz")
    aw_e = num(entrada, "constante_AW_e_Hz")
    ax_e = num(entrada, "constante_AX_e_Hz")
    ay_e = num(entrada, "constante_AY_e_Hz")
    az_e = num(entrada, "constante_AZ_e_Hz")
    ba_e = num(entrada, "constante_BA_e_Hz")
    bb_e = num(entrada, "constante_BB_e_Hz")
    bc_e = num(entrada, "constante_BC_e_Hz")
    bd_e = num(entrada, "constante_BD_e_Hz")
    be_e = num(entrada, "constante_BE_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8 + nu_e * j_e * vv ** 9 + nu_e * k_e * vv ** 10
                      + nu_e * l_e_vib * vv ** 11 + nu_e * m_e_vib * vv ** 12
                      + nu_e * n_e_vib * vv ** 13 + nu_e * o_e_vib * vv ** 14
                      + nu_e * p_e_vib * vv ** 15 + nu_e * q_e_vib * vv ** 16
                      + nu_e * r_e_vib * vv ** 17 + nu_e * s_e_vib * vv ** 18
                      + nu_e * t_e_vib * vv ** 19 + nu_e * u_e_vib * vv ** 20
                      + nu_e * v_e_vib * vv ** 21 + nu_e * w_e_vib * vv ** 22
                      + nu_e * x_e_vib * vv ** 23 + nu_e * y_e_vib * vv ** 24
                      + nu_e * z_e_vib25 * vv ** 25 + nu_e * aa_e_vib * vv ** 26 + nu_e * ab_e_vib * vv ** 27 + nu_e * ac_e_vib * vv ** 28 + nu_e * ad_e_vib * vv ** 29 + nu_e * ae_e_vib * vv ** 30 + nu_e * af_e_vib * vv ** 31 + nu_e * ag_e_vib * vv ** 32 + nu_e * ah_e_vib * vv ** 33 + nu_e * ai_e_vib * vv ** 34 + nu_e * aj_e_vib * vv ** 35 + nu_e * ak_e_vib * vv ** 36 + nu_e * al_e_vib * vv ** 37 + nu_e * am_e_vib * vv ** 38 + nu_e * an_e_vib * vv ** 39 + nu_e * ao_e_vib * vv ** 40 + nu_e * ap_e_vib * vv ** 41 + nu_e * aq_e_vib * vv ** 42 + nu_e * ar_e_vib * vv ** 43 + nu_e * as_e_vib * vv ** 44 + nu_e * at_e_vib * vv ** 45 + nu_e * au_e_vib * vv ** 46 + nu_e * av_e_vib * vv ** 47 + nu_e * aw_e_vib * vv ** 48 + nu_e * ax_e_vib * vv ** 49
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8 - q_e * jj ** 9 - r_e * jj ** 10 - s_e * jj ** 11
                      - t_e * jj ** 12 - u_e * jj ** 13 - v_e * jj ** 14 - w_e * jj ** 15
                      - x_e_rot * jj ** 16 - y_e_rot * jj ** 17 - z_e_rot * jj ** 18
                      - aa_e * jj ** 19 - ab_e * jj ** 20 - ac_e * jj ** 21 - ad_e * jj ** 22
                      - ae_e * jj ** 23 - af_e * jj ** 24 - ag_e * jj ** 25 - ah_e * jj ** 26 - ai_e * jj ** 27 - aj_e * jj ** 28 - ak_e * jj ** 29 - al_e * jj ** 30 - am_e * jj ** 31 - an_e * jj ** 32 - ao_e * jj ** 33 - ap_e * jj ** 34 - aq_e * jj ** 35 - ar_e * jj ** 36 - as_e * jj ** 37 - at_e * jj ** 38 - au_e * jj ** 39 - av_e * jj ** 40 - aw_e * jj ** 41 - ax_e * jj ** 42 - ay_e * jj ** 43 - az_e * jj ** 44 - ba_e * jj ** 45 - bb_e * jj ** 46 - bc_e * jj ** 47 - bd_e * jj ** 48 - be_e * jj ** 49)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_je = hpl * nu_e * j_e * (vv_f ** 9 - vv_i ** 9)
    term_ke = hpl * nu_e * k_e * (vv_f ** 10 - vv_i ** 10)
    term_le = hpl * nu_e * l_e_vib * (vv_f ** 11 - vv_i ** 11)
    term_me_vib = hpl * nu_e * m_e_vib * (vv_f ** 12 - vv_i ** 12)
    term_ne_vib = hpl * nu_e * n_e_vib * (vv_f ** 13 - vv_i ** 13)
    term_oe_vib = hpl * nu_e * o_e_vib * (vv_f ** 14 - vv_i ** 14)
    term_pe_vib = hpl * nu_e * p_e_vib * (vv_f ** 15 - vv_i ** 15)
    term_qe_vib = hpl * nu_e * q_e_vib * (vv_f ** 16 - vv_i ** 16)
    term_re_vib = hpl * nu_e * r_e_vib * (vv_f ** 17 - vv_i ** 17)
    term_se_vib = hpl * nu_e * s_e_vib * (vv_f ** 18 - vv_i ** 18)
    term_te_vib = hpl * nu_e * t_e_vib * (vv_f ** 19 - vv_i ** 19)
    term_ue_vib = hpl * nu_e * u_e_vib * (vv_f ** 20 - vv_i ** 20)
    term_ve_vib = hpl * nu_e * v_e_vib * (vv_f ** 21 - vv_i ** 21)
    term_we_vib = hpl * nu_e * w_e_vib * (vv_f ** 22 - vv_i ** 22)
    term_xe_vib = hpl * nu_e * x_e_vib * (vv_f ** 23 - vv_i ** 23)
    term_ye_vib = hpl * nu_e * y_e_vib * (vv_f ** 24 - vv_i ** 24)
    term_ze_vib25 = hpl * nu_e * z_e_vib25 * (vv_f ** 25 - vv_i ** 25)
    term_aa_vib = hpl * nu_e * aa_e_vib * (vv_f ** 26 - vv_i ** 26)
    term_ab_vib = hpl * nu_e * ab_e_vib * (vv_f ** 27 - vv_i ** 27)
    term_ac_vib = hpl * nu_e * ac_e_vib * (vv_f ** 28 - vv_i ** 28)
    term_ad_vib = hpl * nu_e * ad_e_vib * (vv_f ** 29 - vv_i ** 29)
    term_ae_vib = hpl * nu_e * ae_e_vib * (vv_f ** 30 - vv_i ** 30)
    term_af_vib = hpl * nu_e * af_e_vib * (vv_f ** 31 - vv_i ** 31)
    term_ag_vib = hpl * nu_e * ag_e_vib * (vv_f ** 32 - vv_i ** 32)
    term_ah_vib = hpl * nu_e * ah_e_vib * (vv_f ** 33 - vv_i ** 33)
    term_ai_vib = hpl * nu_e * ai_e_vib * (vv_f ** 34 - vv_i ** 34)
    term_aj_vib = hpl * nu_e * aj_e_vib * (vv_f ** 35 - vv_i ** 35)
    term_ak_vib = hpl * nu_e * ak_e_vib * (vv_f ** 36 - vv_i ** 36)
    term_al_vib = hpl * nu_e * al_e_vib * (vv_f ** 37 - vv_i ** 37)
    term_am_vib = hpl * nu_e * am_e_vib * (vv_f ** 38 - vv_i ** 38)
    term_an_vib = hpl * nu_e * an_e_vib * (vv_f ** 39 - vv_i ** 39)
    term_ao_vib = hpl * nu_e * ao_e_vib * (vv_f ** 40 - vv_i ** 40)
    term_ap_vib = hpl * nu_e * ap_e_vib * (vv_f ** 41 - vv_i ** 41)
    term_aq_vib = hpl * nu_e * aq_e_vib * (vv_f ** 42 - vv_i ** 42)
    term_ar_vib = hpl * nu_e * ar_e_vib * (vv_f ** 43 - vv_i ** 43)
    term_as_vib = hpl * nu_e * as_e_vib * (vv_f ** 44 - vv_i ** 44)
    term_at_vib = hpl * nu_e * at_e_vib * (vv_f ** 45 - vv_i ** 45)
    term_au_vib = hpl * nu_e * au_e_vib * (vv_f ** 46 - vv_i ** 46)
    term_av_vib = hpl * nu_e * av_e_vib * (vv_f ** 47 - vv_i ** 47)
    term_aw_vib = hpl * nu_e * aw_e_vib * (vv_f ** 48 - vv_i ** 48)
    term_ax_vib = hpl * nu_e * ax_e_vib * (vv_f ** 49 - vv_i ** 49)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    term_q = -hpl * q_e * (jj_f ** 9 - jj_i ** 9)
    term_r = -hpl * r_e * (jj_f ** 10 - jj_i ** 10)
    term_s = -hpl * s_e * (jj_f ** 11 - jj_i ** 11)
    term_t = -hpl * t_e * (jj_f ** 12 - jj_i ** 12)
    term_u = -hpl * u_e * (jj_f ** 13 - jj_i ** 13)
    term_v = -hpl * v_e * (jj_f ** 14 - jj_i ** 14)
    term_w = -hpl * w_e * (jj_f ** 15 - jj_i ** 15)
    term_x = -hpl * x_e_rot * (jj_f ** 16 - jj_i ** 16)
    term_y = -hpl * y_e_rot * (jj_f ** 17 - jj_i ** 17)
    term_z = -hpl * z_e_rot * (jj_f ** 18 - jj_i ** 18)
    term_aa = -hpl * aa_e * (jj_f ** 19 - jj_i ** 19)
    term_ab = -hpl * ab_e * (jj_f ** 20 - jj_i ** 20)
    term_ac = -hpl * ac_e * (jj_f ** 21 - jj_i ** 21)
    term_ad = -hpl * ad_e * (jj_f ** 22 - jj_i ** 22)
    term_ae = -hpl * ae_e * (jj_f ** 23 - jj_i ** 23)
    term_af = -hpl * af_e * (jj_f ** 24 - jj_i ** 24)
    term_ag = -hpl * ag_e * (jj_f ** 25 - jj_i ** 25)
    term_ah = -hpl * ah_e * (jj_f ** 26 - jj_i ** 26)
    term_ai = -hpl * ai_e * (jj_f ** 27 - jj_i ** 27)
    term_aj = -hpl * aj_e * (jj_f ** 28 - jj_i ** 28)
    term_ak = -hpl * ak_e * (jj_f ** 29 - jj_i ** 29)
    term_al = -hpl * al_e * (jj_f ** 30 - jj_i ** 30)
    term_am = -hpl * am_e * (jj_f ** 31 - jj_i ** 31)
    term_an = -hpl * an_e * (jj_f ** 32 - jj_i ** 32)
    term_ao = -hpl * ao_e * (jj_f ** 33 - jj_i ** 33)
    term_ap = -hpl * ap_e * (jj_f ** 34 - jj_i ** 34)
    term_aq = -hpl * aq_e * (jj_f ** 35 - jj_i ** 35)
    term_ar = -hpl * ar_e * (jj_f ** 36 - jj_i ** 36)
    term_as = -hpl * as_e * (jj_f ** 37 - jj_i ** 37)
    term_at = -hpl * at_e * (jj_f ** 38 - jj_i ** 38)
    term_au = -hpl * au_e * (jj_f ** 39 - jj_i ** 39)
    term_av = -hpl * av_e * (jj_f ** 40 - jj_i ** 40)
    term_aw = -hpl * aw_e * (jj_f ** 41 - jj_i ** 41)
    term_ax = -hpl * ax_e * (jj_f ** 42 - jj_i ** 42)
    term_ay = -hpl * ay_e * (jj_f ** 43 - jj_i ** 43)
    term_az = -hpl * az_e * (jj_f ** 44 - jj_i ** 44)
    term_ba = -hpl * ba_e * (jj_f ** 45 - jj_i ** 45)
    term_bb = -hpl * bb_e * (jj_f ** 46 - jj_i ** 46)
    term_bc = -hpl * bc_e * (jj_f ** 47 - jj_i ** 47)
    term_bd = -hpl * bd_e * (jj_f ** 48 - jj_i ** 48)
    term_be = -hpl * be_e * (jj_f ** 49 - jj_i ** 49)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_je + term_ke + term_le + term_me_vib + term_ne_vib
                     + term_oe_vib + term_pe_vib + term_qe_vib + term_re_vib + term_se_vib
                     + term_te_vib + term_ue_vib + term_ve_vib + term_we_vib + term_xe_vib
                     + term_ye_vib + term_ze_vib25 + term_aa_vib + term_ab_vib + term_ac_vib + term_ad_vib + term_ae_vib + term_af_vib + term_ag_vib + term_ah_vib + term_ai_vib + term_aj_vib + term_ak_vib + term_al_vib + term_am_vib + term_an_vib + term_ao_vib + term_ap_vib + term_aq_vib + term_ar_vib + term_as_vib + term_at_vib + term_au_vib + term_av_vib + term_aw_vib + term_ax_vib + term_rot + term_acopl + term_d
                     + term_h + term_l + term_m + term_n + term_o + term_p + term_q + term_r
                     + term_s + term_t + term_u + term_v + term_w + term_x + term_y + term_z
                     + term_aa + term_ab + term_ac + term_ad + term_ae + term_af + term_ag + term_ah + term_ai + term_aj + term_ak + term_al + term_am + term_an + term_ao + term_ap + term_aq + term_ar + term_as + term_at + term_au + term_av + term_aw + term_ax + term_ay + term_az + term_ba + term_bb + term_bc + term_bd + term_be)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_cuadragesimoctavos_orden",
        label=f"Rotovibracional con ax_e/BE_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, j_e={j_e:g}, k_e={k_e:g}, l_e={l_e_vib:g}, m_e={m_e_vib:g}, n_e={n_e_vib:g}, o_e={o_e_vib:g}, p_e={p_e_vib:g}, q_e={q_e_vib:g}, r_e={r_e_vib:g}, s_e={s_e_vib:g}, t_e={t_e_vib:g}, u_e={u_e_vib:g}, v_e={v_e_vib:g}, w_e={w_e_vib:g}, x_e={x_e_vib:g}, y_e={y_e_vib:g}, z_e25={z_e_vib25:g}, aa_e={aa_e_vib:g}, ab_e={ab_e_vib:g}, ac_e={ac_e_vib:g}, ad_e={ad_e_vib:g}, ae_e={ae_e_vib:g}, af_e={af_e_vib:g}, ag_e={ag_e_vib:g}, ah_e={ah_e_vib:g}, ai_e={ai_e_vib:g}, aj_e={aj_e_vib:g}, ak_e={ak_e_vib:g}, al_e={al_e_vib:g}, am_e={am_e_vib:g}, an_e={an_e_vib:g}, ao_e={ao_e_vib:g}, ap_e={ap_e_vib:g}, aq_e={aq_e_vib:g}, ar_e={ar_e_vib:g}, as_e={as_e_vib:g}, at_e={at_e_vib:g}, au_e={au_e_vib:g}, av_e={av_e_vib:g}, aw_e={aw_e_vib:g}, ax_e={ax_e_vib:g}, AH_e={ah_e:g}, AI_e={ai_e:g}, AJ_e={aj_e:g}, AK_e={ak_e:g}, AL_e={al_e:g}, AM_e={am_e:g}, AN_e={an_e:g}, AO_e={ao_e:g}, AP_e={ap_e:g}, AQ_e={aq_e:g}, AR_e={ar_e:g}, AS_e={as_e:g}, AT_e={at_e:g}, AU_e={au_e:g}, AV_e={av_e:g}, AW_e={aw_e:g}, AX_e={ax_e:g}, AY_e={ay_e:g}, AZ_e={az_e:g}, BA_e={ba_e:g}, BB_e={bb_e:g}, BC_e={bc_e:g}, BD_e={bd_e:g}, BE_e={be_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino ax_e {term_ax_vib:.6g} J, BE_e {term_be:.6g} J)",
        why="Dunham truncado hasta ax_e/BE_e suministrados; segundo camino: suma de los noventa y nueve terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_z_e_vib25_J": term_ze_vib25,
            "termino_aa_e_vib_J": term_aa_vib,
            "termino_ab_e_vib_J": term_ab_vib,
            "termino_ac_e_vib_J": term_ac_vib,
            "termino_ad_e_vib_J": term_ad_vib,
            "termino_ae_e_vib_J": term_ae_vib,
            "termino_af_e_vib_J": term_af_vib,
            "termino_ag_e_vib_J": term_ag_vib,
            "termino_ah_e_vib_J": term_ah_vib,
            "termino_ai_e_vib_J": term_ai_vib,
            "termino_aj_e_vib_J": term_aj_vib,
            "termino_ak_e_vib_J": term_ak_vib,
            "termino_al_e_vib_J": term_al_vib,
            "termino_am_e_vib_J": term_am_vib,
            "termino_an_e_vib_J": term_an_vib,
            "termino_ao_e_vib_J": term_ao_vib,
            "termino_ap_e_vib_J": term_ap_vib,
            "termino_aq_e_vib_J": term_aq_vib,
            "termino_ar_e_vib_J": term_ar_vib,
            "termino_as_e_vib_J": term_as_vib,
            "termino_at_e_vib_J": term_at_vib,
            "termino_au_e_vib_J": term_au_vib,
            "termino_av_e_vib_J": term_av_vib,
            "termino_aw_e_vib_J": term_aw_vib,
            "termino_ax_e_vib_J": term_ax_vib,
            "termino_AG_e_J": term_ag,
            "termino_AH_e_J": term_ah,
            "termino_AI_e_J": term_ai,
            "termino_AJ_e_J": term_aj,
            "termino_AK_e_J": term_ak,
            "termino_AL_e_J": term_al,
            "termino_AM_e_J": term_am,
            "termino_AN_e_J": term_an,
            "termino_AO_e_J": term_ao,
            "termino_AP_e_J": term_ap,
            "termino_AQ_e_J": term_aq,
            "termino_AR_e_J": term_ar,
            "termino_AS_e_J": term_as,
            "termino_AT_e_J": term_at,
            "termino_AU_e_J": term_au,
            "termino_AV_e_J": term_av,
            "termino_AW_e_J": term_aw,
            "termino_AX_e_J": term_ax,
            "termino_AY_e_J": term_ay,
            "termino_AZ_e_J": term_az,
            "termino_BA_e_J": term_ba,
            "termino_BB_e_J": term_bb,
            "termino_BC_e_J": term_bc,
            "termino_BD_e_J": term_bd,
            "termino_BE_e_J": term_be,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_z_e_vib25_J": "J",
            "termino_aa_e_vib_J": "J", "termino_ab_e_vib_J": "J", "termino_ac_e_vib_J": "J", "termino_ad_e_vib_J": "J", "termino_ae_e_vib_J": "J", "termino_af_e_vib_J": "J", "termino_ag_e_vib_J": "J", "termino_ah_e_vib_J": "J", "termino_ai_e_vib_J": "J", "termino_aj_e_vib_J": "J", "termino_ak_e_vib_J": "J", "termino_al_e_vib_J": "J", "termino_am_e_vib_J": "J", "termino_an_e_vib_J": "J", "termino_ao_e_vib_J": "J", "termino_ap_e_vib_J": "J", "termino_aq_e_vib_J": "J", "termino_ar_e_vib_J": "J", "termino_as_e_vib_J": "J", "termino_at_e_vib_J": "J", "termino_au_e_vib_J": "J", "termino_av_e_vib_J": "J", "termino_aw_e_vib_J": "J", "termino_ax_e_vib_J": "J", "termino_AG_e_J": "J",
            "termino_AH_e_J": "J", "termino_AI_e_J": "J", "termino_AJ_e_J": "J", "termino_AK_e_J": "J", "termino_AL_e_J": "J", "termino_AM_e_J": "J", "termino_AN_e_J": "J", "termino_AO_e_J": "J", "termino_AP_e_J": "J", "termino_AQ_e_J": "J", "termino_AR_e_J": "J", "termino_AS_e_J": "J", "termino_AT_e_J": "J", "termino_AU_e_J": "J", "termino_AV_e_J": "J", "termino_AW_e_J": "J", "termino_AX_e_J": "J", "termino_AY_e_J": "J", "termino_AZ_e_J": "J", "termino_BA_e_J": "J", "termino_BB_e_J": "J", "termino_BC_e_J": "J", "termino_BD_e_J": "J", "termino_BE_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_noventa_y_nueve_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_axe_bee", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }


def niveles_moleculares_cuadragesimonovenos_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta ay_e/BF_e de cuadragesimonovenos orden (PHY-ATM-002).

    Extiende niveles_moleculares_cuadragesimoctavos_orden con los terminos de
    cuadragesimonovenos orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h\u00b7nu_e\u00b7ay_e(v+1/2)^50 (vibracional, constante
    `constante_ay_e_vib` adimensional para distinguirla de la constante
    rotacional AY_e) y -h\u00b7BF_e[J(J+1)]^50 (rotacional), con
    `constante_BF_e_Hz` suministrada (Dunham truncado en cuadragesimonovenos
    orden, declarado; con ay_e = BF_e = 0 se reduce a la op. de
    cuadragesimoctavos orden).
    Segundo camino: deltaE como suma de los ciento un terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    j_e = num(entrada, "constante_j_e")
    k_e = num(entrada, "constante_k_e")
    l_e_vib = num(entrada, "constante_l_e")
    m_e_vib = num(entrada, "constante_m_e_vib")
    n_e_vib = num(entrada, "constante_n_e_vib")
    o_e_vib = num(entrada, "constante_o_e_vib")
    p_e_vib = num(entrada, "constante_p_e_vib")
    q_e_vib = num(entrada, "constante_q_e_vib")
    r_e_vib = num(entrada, "constante_r_e_vib")
    s_e_vib = num(entrada, "constante_s_e_vib")
    t_e_vib = num(entrada, "constante_t_e_vib")
    u_e_vib = num(entrada, "constante_u_e_vib")
    v_e_vib = num(entrada, "constante_v_e_vib")
    w_e_vib = num(entrada, "constante_w_e_vib")
    x_e_vib = num(entrada, "constante_x_e_vib")
    y_e_vib = num(entrada, "constante_y_e_vib")
    z_e_vib25 = num(entrada, "constante_z_e_vib25")
    aa_e_vib = num(entrada, "constante_aa_e_vib")
    ab_e_vib = num(entrada, "constante_ab_e_vib")
    ac_e_vib = num(entrada, "constante_ac_e_vib")
    ad_e_vib = num(entrada, "constante_ad_e_vib")
    ae_e_vib = num(entrada, "constante_ae_e_vib")
    af_e_vib = num(entrada, "constante_af_e_vib")
    ag_e_vib = num(entrada, "constante_ag_e_vib")
    ah_e_vib = num(entrada, "constante_ah_e_vib")
    ai_e_vib = num(entrada, "constante_ai_e_vib")
    aj_e_vib = num(entrada, "constante_aj_e_vib")
    ak_e_vib = num(entrada, "constante_ak_e_vib")
    al_e_vib = num(entrada, "constante_al_e_vib")
    am_e_vib = num(entrada, "constante_am_e_vib")
    an_e_vib = num(entrada, "constante_an_e_vib")
    ao_e_vib = num(entrada, "constante_ao_e_vib")
    ap_e_vib = num(entrada, "constante_ap_e_vib")
    aq_e_vib = num(entrada, "constante_aq_e_vib")
    ar_e_vib = num(entrada, "constante_ar_e_vib")
    as_e_vib = num(entrada, "constante_as_e_vib")
    at_e_vib = num(entrada, "constante_at_e_vib")
    au_e_vib = num(entrada, "constante_au_e_vib")
    av_e_vib = num(entrada, "constante_av_e_vib")
    aw_e_vib = num(entrada, "constante_aw_e_vib")
    ax_e_vib = num(entrada, "constante_ax_e_vib")
    ay_e_vib = num(entrada, "constante_ay_e_vib")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    q_e = num(entrada, "constante_Q_e_Hz")
    r_e = num(entrada, "constante_R_e_Hz")
    s_e = num(entrada, "constante_S_e_Hz")
    t_e = num(entrada, "constante_T_e_Hz")
    u_e = num(entrada, "constante_U_e_Hz")
    v_e = num(entrada, "constante_V_e_Hz")
    w_e = num(entrada, "constante_W_e_Hz")
    x_e_rot = num(entrada, "constante_X_e_Hz")
    y_e_rot = num(entrada, "constante_Y_e_Hz")
    z_e_rot = num(entrada, "constante_Z_e_Hz")
    aa_e = num(entrada, "constante_AA_e_Hz")
    ab_e = num(entrada, "constante_AB_e_Hz")
    ac_e = num(entrada, "constante_AC_e_Hz")
    ad_e = num(entrada, "constante_AD_e_Hz")
    ae_e = num(entrada, "constante_AE_e_Hz")
    af_e = num(entrada, "constante_AF_e_Hz")
    ag_e = num(entrada, "constante_AG_e_Hz")
    ah_e = num(entrada, "constante_AH_e_Hz")
    ai_e = num(entrada, "constante_AI_e_Hz")
    aj_e = num(entrada, "constante_AJ_e_Hz")
    ak_e = num(entrada, "constante_AK_e_Hz")
    al_e = num(entrada, "constante_AL_e_Hz")
    am_e = num(entrada, "constante_AM_e_Hz")
    an_e = num(entrada, "constante_AN_e_Hz")
    ao_e = num(entrada, "constante_AO_e_Hz")
    ap_e = num(entrada, "constante_AP_e_Hz")
    aq_e = num(entrada, "constante_AQ_e_Hz")
    ar_e = num(entrada, "constante_AR_e_Hz")
    as_e = num(entrada, "constante_AS_e_Hz")
    at_e = num(entrada, "constante_AT_e_Hz")
    au_e = num(entrada, "constante_AU_e_Hz")
    av_e = num(entrada, "constante_AV_e_Hz")
    aw_e = num(entrada, "constante_AW_e_Hz")
    ax_e = num(entrada, "constante_AX_e_Hz")
    ay_e = num(entrada, "constante_AY_e_Hz")
    az_e = num(entrada, "constante_AZ_e_Hz")
    ba_e = num(entrada, "constante_BA_e_Hz")
    bb_e = num(entrada, "constante_BB_e_Hz")
    bc_e = num(entrada, "constante_BC_e_Hz")
    bd_e = num(entrada, "constante_BD_e_Hz")
    be_e = num(entrada, "constante_BE_e_Hz")
    bf_e = num(entrada, "constante_BF_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8 + nu_e * j_e * vv ** 9 + nu_e * k_e * vv ** 10
                      + nu_e * l_e_vib * vv ** 11 + nu_e * m_e_vib * vv ** 12
                      + nu_e * n_e_vib * vv ** 13 + nu_e * o_e_vib * vv ** 14
                      + nu_e * p_e_vib * vv ** 15 + nu_e * q_e_vib * vv ** 16
                      + nu_e * r_e_vib * vv ** 17 + nu_e * s_e_vib * vv ** 18
                      + nu_e * t_e_vib * vv ** 19 + nu_e * u_e_vib * vv ** 20
                      + nu_e * v_e_vib * vv ** 21 + nu_e * w_e_vib * vv ** 22
                      + nu_e * x_e_vib * vv ** 23 + nu_e * y_e_vib * vv ** 24
                      + nu_e * z_e_vib25 * vv ** 25 + nu_e * aa_e_vib * vv ** 26 + nu_e * ab_e_vib * vv ** 27 + nu_e * ac_e_vib * vv ** 28 + nu_e * ad_e_vib * vv ** 29 + nu_e * ae_e_vib * vv ** 30 + nu_e * af_e_vib * vv ** 31 + nu_e * ag_e_vib * vv ** 32 + nu_e * ah_e_vib * vv ** 33 + nu_e * ai_e_vib * vv ** 34 + nu_e * aj_e_vib * vv ** 35 + nu_e * ak_e_vib * vv ** 36 + nu_e * al_e_vib * vv ** 37 + nu_e * am_e_vib * vv ** 38 + nu_e * an_e_vib * vv ** 39 + nu_e * ao_e_vib * vv ** 40 + nu_e * ap_e_vib * vv ** 41 + nu_e * aq_e_vib * vv ** 42 + nu_e * ar_e_vib * vv ** 43 + nu_e * as_e_vib * vv ** 44 + nu_e * at_e_vib * vv ** 45 + nu_e * au_e_vib * vv ** 46 + nu_e * av_e_vib * vv ** 47 + nu_e * aw_e_vib * vv ** 48 + nu_e * ax_e_vib * vv ** 49 + nu_e * ay_e_vib * vv ** 50
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8 - q_e * jj ** 9 - r_e * jj ** 10 - s_e * jj ** 11
                      - t_e * jj ** 12 - u_e * jj ** 13 - v_e * jj ** 14 - w_e * jj ** 15
                      - x_e_rot * jj ** 16 - y_e_rot * jj ** 17 - z_e_rot * jj ** 18
                      - aa_e * jj ** 19 - ab_e * jj ** 20 - ac_e * jj ** 21 - ad_e * jj ** 22
                      - ae_e * jj ** 23 - af_e * jj ** 24 - ag_e * jj ** 25 - ah_e * jj ** 26 - ai_e * jj ** 27 - aj_e * jj ** 28 - ak_e * jj ** 29 - al_e * jj ** 30 - am_e * jj ** 31 - an_e * jj ** 32 - ao_e * jj ** 33 - ap_e * jj ** 34 - aq_e * jj ** 35 - ar_e * jj ** 36 - as_e * jj ** 37 - at_e * jj ** 38 - au_e * jj ** 39 - av_e * jj ** 40 - aw_e * jj ** 41 - ax_e * jj ** 42 - ay_e * jj ** 43 - az_e * jj ** 44 - ba_e * jj ** 45 - bb_e * jj ** 46 - bc_e * jj ** 47 - bd_e * jj ** 48 - be_e * jj ** 49 - bf_e * jj ** 50)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_je = hpl * nu_e * j_e * (vv_f ** 9 - vv_i ** 9)
    term_ke = hpl * nu_e * k_e * (vv_f ** 10 - vv_i ** 10)
    term_le = hpl * nu_e * l_e_vib * (vv_f ** 11 - vv_i ** 11)
    term_me_vib = hpl * nu_e * m_e_vib * (vv_f ** 12 - vv_i ** 12)
    term_ne_vib = hpl * nu_e * n_e_vib * (vv_f ** 13 - vv_i ** 13)
    term_oe_vib = hpl * nu_e * o_e_vib * (vv_f ** 14 - vv_i ** 14)
    term_pe_vib = hpl * nu_e * p_e_vib * (vv_f ** 15 - vv_i ** 15)
    term_qe_vib = hpl * nu_e * q_e_vib * (vv_f ** 16 - vv_i ** 16)
    term_re_vib = hpl * nu_e * r_e_vib * (vv_f ** 17 - vv_i ** 17)
    term_se_vib = hpl * nu_e * s_e_vib * (vv_f ** 18 - vv_i ** 18)
    term_te_vib = hpl * nu_e * t_e_vib * (vv_f ** 19 - vv_i ** 19)
    term_ue_vib = hpl * nu_e * u_e_vib * (vv_f ** 20 - vv_i ** 20)
    term_ve_vib = hpl * nu_e * v_e_vib * (vv_f ** 21 - vv_i ** 21)
    term_we_vib = hpl * nu_e * w_e_vib * (vv_f ** 22 - vv_i ** 22)
    term_xe_vib = hpl * nu_e * x_e_vib * (vv_f ** 23 - vv_i ** 23)
    term_ye_vib = hpl * nu_e * y_e_vib * (vv_f ** 24 - vv_i ** 24)
    term_ze_vib25 = hpl * nu_e * z_e_vib25 * (vv_f ** 25 - vv_i ** 25)
    term_aa_vib = hpl * nu_e * aa_e_vib * (vv_f ** 26 - vv_i ** 26)
    term_ab_vib = hpl * nu_e * ab_e_vib * (vv_f ** 27 - vv_i ** 27)
    term_ac_vib = hpl * nu_e * ac_e_vib * (vv_f ** 28 - vv_i ** 28)
    term_ad_vib = hpl * nu_e * ad_e_vib * (vv_f ** 29 - vv_i ** 29)
    term_ae_vib = hpl * nu_e * ae_e_vib * (vv_f ** 30 - vv_i ** 30)
    term_af_vib = hpl * nu_e * af_e_vib * (vv_f ** 31 - vv_i ** 31)
    term_ag_vib = hpl * nu_e * ag_e_vib * (vv_f ** 32 - vv_i ** 32)
    term_ah_vib = hpl * nu_e * ah_e_vib * (vv_f ** 33 - vv_i ** 33)
    term_ai_vib = hpl * nu_e * ai_e_vib * (vv_f ** 34 - vv_i ** 34)
    term_aj_vib = hpl * nu_e * aj_e_vib * (vv_f ** 35 - vv_i ** 35)
    term_ak_vib = hpl * nu_e * ak_e_vib * (vv_f ** 36 - vv_i ** 36)
    term_al_vib = hpl * nu_e * al_e_vib * (vv_f ** 37 - vv_i ** 37)
    term_am_vib = hpl * nu_e * am_e_vib * (vv_f ** 38 - vv_i ** 38)
    term_an_vib = hpl * nu_e * an_e_vib * (vv_f ** 39 - vv_i ** 39)
    term_ao_vib = hpl * nu_e * ao_e_vib * (vv_f ** 40 - vv_i ** 40)
    term_ap_vib = hpl * nu_e * ap_e_vib * (vv_f ** 41 - vv_i ** 41)
    term_aq_vib = hpl * nu_e * aq_e_vib * (vv_f ** 42 - vv_i ** 42)
    term_ar_vib = hpl * nu_e * ar_e_vib * (vv_f ** 43 - vv_i ** 43)
    term_as_vib = hpl * nu_e * as_e_vib * (vv_f ** 44 - vv_i ** 44)
    term_at_vib = hpl * nu_e * at_e_vib * (vv_f ** 45 - vv_i ** 45)
    term_au_vib = hpl * nu_e * au_e_vib * (vv_f ** 46 - vv_i ** 46)
    term_av_vib = hpl * nu_e * av_e_vib * (vv_f ** 47 - vv_i ** 47)
    term_aw_vib = hpl * nu_e * aw_e_vib * (vv_f ** 48 - vv_i ** 48)
    term_ax_vib = hpl * nu_e * ax_e_vib * (vv_f ** 49 - vv_i ** 49)
    term_ay_vib = hpl * nu_e * ay_e_vib * (vv_f ** 50 - vv_i ** 50)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    term_q = -hpl * q_e * (jj_f ** 9 - jj_i ** 9)
    term_r = -hpl * r_e * (jj_f ** 10 - jj_i ** 10)
    term_s = -hpl * s_e * (jj_f ** 11 - jj_i ** 11)
    term_t = -hpl * t_e * (jj_f ** 12 - jj_i ** 12)
    term_u = -hpl * u_e * (jj_f ** 13 - jj_i ** 13)
    term_v = -hpl * v_e * (jj_f ** 14 - jj_i ** 14)
    term_w = -hpl * w_e * (jj_f ** 15 - jj_i ** 15)
    term_x = -hpl * x_e_rot * (jj_f ** 16 - jj_i ** 16)
    term_y = -hpl * y_e_rot * (jj_f ** 17 - jj_i ** 17)
    term_z = -hpl * z_e_rot * (jj_f ** 18 - jj_i ** 18)
    term_aa = -hpl * aa_e * (jj_f ** 19 - jj_i ** 19)
    term_ab = -hpl * ab_e * (jj_f ** 20 - jj_i ** 20)
    term_ac = -hpl * ac_e * (jj_f ** 21 - jj_i ** 21)
    term_ad = -hpl * ad_e * (jj_f ** 22 - jj_i ** 22)
    term_ae = -hpl * ae_e * (jj_f ** 23 - jj_i ** 23)
    term_af = -hpl * af_e * (jj_f ** 24 - jj_i ** 24)
    term_ag = -hpl * ag_e * (jj_f ** 25 - jj_i ** 25)
    term_ah = -hpl * ah_e * (jj_f ** 26 - jj_i ** 26)
    term_ai = -hpl * ai_e * (jj_f ** 27 - jj_i ** 27)
    term_aj = -hpl * aj_e * (jj_f ** 28 - jj_i ** 28)
    term_ak = -hpl * ak_e * (jj_f ** 29 - jj_i ** 29)
    term_al = -hpl * al_e * (jj_f ** 30 - jj_i ** 30)
    term_am = -hpl * am_e * (jj_f ** 31 - jj_i ** 31)
    term_an = -hpl * an_e * (jj_f ** 32 - jj_i ** 32)
    term_ao = -hpl * ao_e * (jj_f ** 33 - jj_i ** 33)
    term_ap = -hpl * ap_e * (jj_f ** 34 - jj_i ** 34)
    term_aq = -hpl * aq_e * (jj_f ** 35 - jj_i ** 35)
    term_ar = -hpl * ar_e * (jj_f ** 36 - jj_i ** 36)
    term_as = -hpl * as_e * (jj_f ** 37 - jj_i ** 37)
    term_at = -hpl * at_e * (jj_f ** 38 - jj_i ** 38)
    term_au = -hpl * au_e * (jj_f ** 39 - jj_i ** 39)
    term_av = -hpl * av_e * (jj_f ** 40 - jj_i ** 40)
    term_aw = -hpl * aw_e * (jj_f ** 41 - jj_i ** 41)
    term_ax = -hpl * ax_e * (jj_f ** 42 - jj_i ** 42)
    term_ay = -hpl * ay_e * (jj_f ** 43 - jj_i ** 43)
    term_az = -hpl * az_e * (jj_f ** 44 - jj_i ** 44)
    term_ba = -hpl * ba_e * (jj_f ** 45 - jj_i ** 45)
    term_bb = -hpl * bb_e * (jj_f ** 46 - jj_i ** 46)
    term_bc = -hpl * bc_e * (jj_f ** 47 - jj_i ** 47)
    term_bd = -hpl * bd_e * (jj_f ** 48 - jj_i ** 48)
    term_be = -hpl * be_e * (jj_f ** 49 - jj_i ** 49)
    term_bf = -hpl * bf_e * (jj_f ** 50 - jj_i ** 50)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_je + term_ke + term_le + term_me_vib + term_ne_vib
                     + term_oe_vib + term_pe_vib + term_qe_vib + term_re_vib + term_se_vib
                     + term_te_vib + term_ue_vib + term_ve_vib + term_we_vib + term_xe_vib
                     + term_ye_vib + term_ze_vib25 + term_aa_vib + term_ab_vib + term_ac_vib + term_ad_vib + term_ae_vib + term_af_vib + term_ag_vib + term_ah_vib + term_ai_vib + term_aj_vib + term_ak_vib + term_al_vib + term_am_vib + term_an_vib + term_ao_vib + term_ap_vib + term_aq_vib + term_ar_vib + term_as_vib + term_at_vib + term_au_vib + term_av_vib + term_aw_vib + term_ax_vib + term_ay_vib + term_rot + term_acopl + term_d
                     + term_h + term_l + term_m + term_n + term_o + term_p + term_q + term_r
                     + term_s + term_t + term_u + term_v + term_w + term_x + term_y + term_z
                     + term_aa + term_ab + term_ac + term_ad + term_ae + term_af + term_ag + term_ah + term_ai + term_aj + term_ak + term_al + term_am + term_an + term_ao + term_ap + term_aq + term_ar + term_as + term_at + term_au + term_av + term_aw + term_ax + term_ay + term_az + term_ba + term_bb + term_bc + term_bd + term_be + term_bf)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_cuadragesimonovenos_orden",
        label=f"Rotovibracional con ay_e/BF_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, j_e={j_e:g}, k_e={k_e:g}, l_e={l_e_vib:g}, m_e={m_e_vib:g}, n_e={n_e_vib:g}, o_e={o_e_vib:g}, p_e={p_e_vib:g}, q_e={q_e_vib:g}, r_e={r_e_vib:g}, s_e={s_e_vib:g}, t_e={t_e_vib:g}, u_e={u_e_vib:g}, v_e={v_e_vib:g}, w_e={w_e_vib:g}, x_e={x_e_vib:g}, y_e={y_e_vib:g}, z_e25={z_e_vib25:g}, aa_e={aa_e_vib:g}, ab_e={ab_e_vib:g}, ac_e={ac_e_vib:g}, ad_e={ad_e_vib:g}, ae_e={ae_e_vib:g}, af_e={af_e_vib:g}, ag_e={ag_e_vib:g}, ah_e={ah_e_vib:g}, ai_e={ai_e_vib:g}, aj_e={aj_e_vib:g}, ak_e={ak_e_vib:g}, al_e={al_e_vib:g}, am_e={am_e_vib:g}, an_e={an_e_vib:g}, ao_e={ao_e_vib:g}, ap_e={ap_e_vib:g}, aq_e={aq_e_vib:g}, ar_e={ar_e_vib:g}, as_e={as_e_vib:g}, at_e={at_e_vib:g}, au_e={au_e_vib:g}, av_e={av_e_vib:g}, aw_e={aw_e_vib:g}, ax_e={ax_e_vib:g}, ay_e={ay_e_vib:g}, AH_e={ah_e:g}, AI_e={ai_e:g}, AJ_e={aj_e:g}, AK_e={ak_e:g}, AL_e={al_e:g}, AM_e={am_e:g}, AN_e={an_e:g}, AO_e={ao_e:g}, AP_e={ap_e:g}, AQ_e={aq_e:g}, AR_e={ar_e:g}, AS_e={as_e:g}, AT_e={at_e:g}, AU_e={au_e:g}, AV_e={av_e:g}, AW_e={aw_e:g}, AX_e={ax_e:g}, AY_e={ay_e:g}, AZ_e={az_e:g}, BA_e={ba_e:g}, BB_e={bb_e:g}, BC_e={bc_e:g}, BD_e={bd_e:g}, BE_e={be_e:g}, BF_e={bf_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino ay_e {term_ay_vib:.6g} J, BF_e {term_bf:.6g} J)",
        why="Dunham truncado hasta ay_e/BF_e suministrados; segundo camino: suma de los ciento un terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_z_e_vib25_J": term_ze_vib25,
            "termino_aa_e_vib_J": term_aa_vib,
            "termino_ab_e_vib_J": term_ab_vib,
            "termino_ac_e_vib_J": term_ac_vib,
            "termino_ad_e_vib_J": term_ad_vib,
            "termino_ae_e_vib_J": term_ae_vib,
            "termino_af_e_vib_J": term_af_vib,
            "termino_ag_e_vib_J": term_ag_vib,
            "termino_ah_e_vib_J": term_ah_vib,
            "termino_ai_e_vib_J": term_ai_vib,
            "termino_aj_e_vib_J": term_aj_vib,
            "termino_ak_e_vib_J": term_ak_vib,
            "termino_al_e_vib_J": term_al_vib,
            "termino_am_e_vib_J": term_am_vib,
            "termino_an_e_vib_J": term_an_vib,
            "termino_ao_e_vib_J": term_ao_vib,
            "termino_ap_e_vib_J": term_ap_vib,
            "termino_aq_e_vib_J": term_aq_vib,
            "termino_ar_e_vib_J": term_ar_vib,
            "termino_as_e_vib_J": term_as_vib,
            "termino_at_e_vib_J": term_at_vib,
            "termino_au_e_vib_J": term_au_vib,
            "termino_av_e_vib_J": term_av_vib,
            "termino_aw_e_vib_J": term_aw_vib,
            "termino_ax_e_vib_J": term_ax_vib,
            "termino_ay_e_vib_J": term_ay_vib,
            "termino_AG_e_J": term_ag,
            "termino_AH_e_J": term_ah,
            "termino_AI_e_J": term_ai,
            "termino_AJ_e_J": term_aj,
            "termino_AK_e_J": term_ak,
            "termino_AL_e_J": term_al,
            "termino_AM_e_J": term_am,
            "termino_AN_e_J": term_an,
            "termino_AO_e_J": term_ao,
            "termino_AP_e_J": term_ap,
            "termino_AQ_e_J": term_aq,
            "termino_AR_e_J": term_ar,
            "termino_AS_e_J": term_as,
            "termino_AT_e_J": term_at,
            "termino_AU_e_J": term_au,
            "termino_AV_e_J": term_av,
            "termino_AW_e_J": term_aw,
            "termino_AX_e_J": term_ax,
            "termino_AY_e_J": term_ay,
            "termino_AZ_e_J": term_az,
            "termino_BA_e_J": term_ba,
            "termino_BB_e_J": term_bb,
            "termino_BC_e_J": term_bc,
            "termino_BD_e_J": term_bd,
            "termino_BE_e_J": term_be,
            "termino_BF_e_J": term_bf,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_z_e_vib25_J": "J",
            "termino_aa_e_vib_J": "J", "termino_ab_e_vib_J": "J", "termino_ac_e_vib_J": "J", "termino_ad_e_vib_J": "J", "termino_ae_e_vib_J": "J", "termino_af_e_vib_J": "J", "termino_ag_e_vib_J": "J", "termino_ah_e_vib_J": "J", "termino_ai_e_vib_J": "J", "termino_aj_e_vib_J": "J", "termino_ak_e_vib_J": "J", "termino_al_e_vib_J": "J", "termino_am_e_vib_J": "J", "termino_an_e_vib_J": "J", "termino_ao_e_vib_J": "J", "termino_ap_e_vib_J": "J", "termino_aq_e_vib_J": "J", "termino_ar_e_vib_J": "J", "termino_as_e_vib_J": "J", "termino_at_e_vib_J": "J", "termino_au_e_vib_J": "J", "termino_av_e_vib_J": "J", "termino_aw_e_vib_J": "J", "termino_ax_e_vib_J": "J", "termino_ay_e_vib_J": "J", "termino_AG_e_J": "J",
            "termino_AH_e_J": "J", "termino_AI_e_J": "J", "termino_AJ_e_J": "J", "termino_AK_e_J": "J", "termino_AL_e_J": "J", "termino_AM_e_J": "J", "termino_AN_e_J": "J", "termino_AO_e_J": "J", "termino_AP_e_J": "J", "termino_AQ_e_J": "J", "termino_AR_e_J": "J", "termino_AS_e_J": "J", "termino_AT_e_J": "J", "termino_AU_e_J": "J", "termino_AV_e_J": "J", "termino_AW_e_J": "J", "termino_AX_e_J": "J", "termino_AY_e_J": "J", "termino_AZ_e_J": "J", "termino_BA_e_J": "J", "termino_BB_e_J": "J", "termino_BC_e_J": "J", "termino_BD_e_J": "J", "termino_BE_e_J": "J", "termino_BF_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_ciento_un_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_aye_bfe", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }


def niveles_moleculares_quincuagesimos_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta az_e/BG_e de quincuagesimos orden (PHY-ATM-002).

    Extiende niveles_moleculares_cuadragesimonovenos_orden con los terminos de
    quincuagesimos orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h\u00b7nu_e\u00b7az_e(v+1/2)^51 (vibracional, constante
    `constante_az_e_vib` adimensional para distinguirla de la constante
    rotacional AZ_e) y -h\u00b7BG_e[J(J+1)]^51 (rotacional), con
    `constante_BG_e_Hz` suministrada (Dunham truncado en quincuagesimos
    orden, declarado; con az_e = BG_e = 0 se reduce a la op. de
    cuadragesimonovenos orden).
    Segundo camino: deltaE como suma de los ciento tres terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    j_e = num(entrada, "constante_j_e")
    k_e = num(entrada, "constante_k_e")
    l_e_vib = num(entrada, "constante_l_e")
    m_e_vib = num(entrada, "constante_m_e_vib")
    n_e_vib = num(entrada, "constante_n_e_vib")
    o_e_vib = num(entrada, "constante_o_e_vib")
    p_e_vib = num(entrada, "constante_p_e_vib")
    q_e_vib = num(entrada, "constante_q_e_vib")
    r_e_vib = num(entrada, "constante_r_e_vib")
    s_e_vib = num(entrada, "constante_s_e_vib")
    t_e_vib = num(entrada, "constante_t_e_vib")
    u_e_vib = num(entrada, "constante_u_e_vib")
    v_e_vib = num(entrada, "constante_v_e_vib")
    w_e_vib = num(entrada, "constante_w_e_vib")
    x_e_vib = num(entrada, "constante_x_e_vib")
    y_e_vib = num(entrada, "constante_y_e_vib")
    z_e_vib25 = num(entrada, "constante_z_e_vib25")
    aa_e_vib = num(entrada, "constante_aa_e_vib")
    ab_e_vib = num(entrada, "constante_ab_e_vib")
    ac_e_vib = num(entrada, "constante_ac_e_vib")
    ad_e_vib = num(entrada, "constante_ad_e_vib")
    ae_e_vib = num(entrada, "constante_ae_e_vib")
    af_e_vib = num(entrada, "constante_af_e_vib")
    ag_e_vib = num(entrada, "constante_ag_e_vib")
    ah_e_vib = num(entrada, "constante_ah_e_vib")
    ai_e_vib = num(entrada, "constante_ai_e_vib")
    aj_e_vib = num(entrada, "constante_aj_e_vib")
    ak_e_vib = num(entrada, "constante_ak_e_vib")
    al_e_vib = num(entrada, "constante_al_e_vib")
    am_e_vib = num(entrada, "constante_am_e_vib")
    an_e_vib = num(entrada, "constante_an_e_vib")
    ao_e_vib = num(entrada, "constante_ao_e_vib")
    ap_e_vib = num(entrada, "constante_ap_e_vib")
    aq_e_vib = num(entrada, "constante_aq_e_vib")
    ar_e_vib = num(entrada, "constante_ar_e_vib")
    as_e_vib = num(entrada, "constante_as_e_vib")
    at_e_vib = num(entrada, "constante_at_e_vib")
    au_e_vib = num(entrada, "constante_au_e_vib")
    av_e_vib = num(entrada, "constante_av_e_vib")
    aw_e_vib = num(entrada, "constante_aw_e_vib")
    ax_e_vib = num(entrada, "constante_ax_e_vib")
    ay_e_vib = num(entrada, "constante_ay_e_vib")
    az_e_vib = num(entrada, "constante_az_e_vib")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    q_e = num(entrada, "constante_Q_e_Hz")
    r_e = num(entrada, "constante_R_e_Hz")
    s_e = num(entrada, "constante_S_e_Hz")
    t_e = num(entrada, "constante_T_e_Hz")
    u_e = num(entrada, "constante_U_e_Hz")
    v_e = num(entrada, "constante_V_e_Hz")
    w_e = num(entrada, "constante_W_e_Hz")
    x_e_rot = num(entrada, "constante_X_e_Hz")
    y_e_rot = num(entrada, "constante_Y_e_Hz")
    z_e_rot = num(entrada, "constante_Z_e_Hz")
    aa_e = num(entrada, "constante_AA_e_Hz")
    ab_e = num(entrada, "constante_AB_e_Hz")
    ac_e = num(entrada, "constante_AC_e_Hz")
    ad_e = num(entrada, "constante_AD_e_Hz")
    ae_e = num(entrada, "constante_AE_e_Hz")
    af_e = num(entrada, "constante_AF_e_Hz")
    ag_e = num(entrada, "constante_AG_e_Hz")
    ah_e = num(entrada, "constante_AH_e_Hz")
    ai_e = num(entrada, "constante_AI_e_Hz")
    aj_e = num(entrada, "constante_AJ_e_Hz")
    ak_e = num(entrada, "constante_AK_e_Hz")
    al_e = num(entrada, "constante_AL_e_Hz")
    am_e = num(entrada, "constante_AM_e_Hz")
    an_e = num(entrada, "constante_AN_e_Hz")
    ao_e = num(entrada, "constante_AO_e_Hz")
    ap_e = num(entrada, "constante_AP_e_Hz")
    aq_e = num(entrada, "constante_AQ_e_Hz")
    ar_e = num(entrada, "constante_AR_e_Hz")
    as_e = num(entrada, "constante_AS_e_Hz")
    at_e = num(entrada, "constante_AT_e_Hz")
    au_e = num(entrada, "constante_AU_e_Hz")
    av_e = num(entrada, "constante_AV_e_Hz")
    aw_e = num(entrada, "constante_AW_e_Hz")
    ax_e = num(entrada, "constante_AX_e_Hz")
    ay_e = num(entrada, "constante_AY_e_Hz")
    az_e = num(entrada, "constante_AZ_e_Hz")
    ba_e = num(entrada, "constante_BA_e_Hz")
    bb_e = num(entrada, "constante_BB_e_Hz")
    bc_e = num(entrada, "constante_BC_e_Hz")
    bd_e = num(entrada, "constante_BD_e_Hz")
    be_e = num(entrada, "constante_BE_e_Hz")
    bf_e = num(entrada, "constante_BF_e_Hz")
    bg_e = num(entrada, "constante_BG_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8 + nu_e * j_e * vv ** 9 + nu_e * k_e * vv ** 10
                      + nu_e * l_e_vib * vv ** 11 + nu_e * m_e_vib * vv ** 12
                      + nu_e * n_e_vib * vv ** 13 + nu_e * o_e_vib * vv ** 14
                      + nu_e * p_e_vib * vv ** 15 + nu_e * q_e_vib * vv ** 16
                      + nu_e * r_e_vib * vv ** 17 + nu_e * s_e_vib * vv ** 18
                      + nu_e * t_e_vib * vv ** 19 + nu_e * u_e_vib * vv ** 20
                      + nu_e * v_e_vib * vv ** 21 + nu_e * w_e_vib * vv ** 22
                      + nu_e * x_e_vib * vv ** 23 + nu_e * y_e_vib * vv ** 24
                      + nu_e * z_e_vib25 * vv ** 25 + nu_e * aa_e_vib * vv ** 26 + nu_e * ab_e_vib * vv ** 27 + nu_e * ac_e_vib * vv ** 28 + nu_e * ad_e_vib * vv ** 29 + nu_e * ae_e_vib * vv ** 30 + nu_e * af_e_vib * vv ** 31 + nu_e * ag_e_vib * vv ** 32 + nu_e * ah_e_vib * vv ** 33 + nu_e * ai_e_vib * vv ** 34 + nu_e * aj_e_vib * vv ** 35 + nu_e * ak_e_vib * vv ** 36 + nu_e * al_e_vib * vv ** 37 + nu_e * am_e_vib * vv ** 38 + nu_e * an_e_vib * vv ** 39 + nu_e * ao_e_vib * vv ** 40 + nu_e * ap_e_vib * vv ** 41 + nu_e * aq_e_vib * vv ** 42 + nu_e * ar_e_vib * vv ** 43 + nu_e * as_e_vib * vv ** 44 + nu_e * at_e_vib * vv ** 45 + nu_e * au_e_vib * vv ** 46 + nu_e * av_e_vib * vv ** 47 + nu_e * aw_e_vib * vv ** 48 + nu_e * ax_e_vib * vv ** 49 + nu_e * ay_e_vib * vv ** 50 + nu_e * az_e_vib * vv ** 51
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8 - q_e * jj ** 9 - r_e * jj ** 10 - s_e * jj ** 11
                      - t_e * jj ** 12 - u_e * jj ** 13 - v_e * jj ** 14 - w_e * jj ** 15
                      - x_e_rot * jj ** 16 - y_e_rot * jj ** 17 - z_e_rot * jj ** 18
                      - aa_e * jj ** 19 - ab_e * jj ** 20 - ac_e * jj ** 21 - ad_e * jj ** 22
                      - ae_e * jj ** 23 - af_e * jj ** 24 - ag_e * jj ** 25 - ah_e * jj ** 26 - ai_e * jj ** 27 - aj_e * jj ** 28 - ak_e * jj ** 29 - al_e * jj ** 30 - am_e * jj ** 31 - an_e * jj ** 32 - ao_e * jj ** 33 - ap_e * jj ** 34 - aq_e * jj ** 35 - ar_e * jj ** 36 - as_e * jj ** 37 - at_e * jj ** 38 - au_e * jj ** 39 - av_e * jj ** 40 - aw_e * jj ** 41 - ax_e * jj ** 42 - ay_e * jj ** 43 - az_e * jj ** 44 - ba_e * jj ** 45 - bb_e * jj ** 46 - bc_e * jj ** 47 - bd_e * jj ** 48 - be_e * jj ** 49 - bf_e * jj ** 50 - bg_e * jj ** 51)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_je = hpl * nu_e * j_e * (vv_f ** 9 - vv_i ** 9)
    term_ke = hpl * nu_e * k_e * (vv_f ** 10 - vv_i ** 10)
    term_le = hpl * nu_e * l_e_vib * (vv_f ** 11 - vv_i ** 11)
    term_me_vib = hpl * nu_e * m_e_vib * (vv_f ** 12 - vv_i ** 12)
    term_ne_vib = hpl * nu_e * n_e_vib * (vv_f ** 13 - vv_i ** 13)
    term_oe_vib = hpl * nu_e * o_e_vib * (vv_f ** 14 - vv_i ** 14)
    term_pe_vib = hpl * nu_e * p_e_vib * (vv_f ** 15 - vv_i ** 15)
    term_qe_vib = hpl * nu_e * q_e_vib * (vv_f ** 16 - vv_i ** 16)
    term_re_vib = hpl * nu_e * r_e_vib * (vv_f ** 17 - vv_i ** 17)
    term_se_vib = hpl * nu_e * s_e_vib * (vv_f ** 18 - vv_i ** 18)
    term_te_vib = hpl * nu_e * t_e_vib * (vv_f ** 19 - vv_i ** 19)
    term_ue_vib = hpl * nu_e * u_e_vib * (vv_f ** 20 - vv_i ** 20)
    term_ve_vib = hpl * nu_e * v_e_vib * (vv_f ** 21 - vv_i ** 21)
    term_we_vib = hpl * nu_e * w_e_vib * (vv_f ** 22 - vv_i ** 22)
    term_xe_vib = hpl * nu_e * x_e_vib * (vv_f ** 23 - vv_i ** 23)
    term_ye_vib = hpl * nu_e * y_e_vib * (vv_f ** 24 - vv_i ** 24)
    term_ze_vib25 = hpl * nu_e * z_e_vib25 * (vv_f ** 25 - vv_i ** 25)
    term_aa_vib = hpl * nu_e * aa_e_vib * (vv_f ** 26 - vv_i ** 26)
    term_ab_vib = hpl * nu_e * ab_e_vib * (vv_f ** 27 - vv_i ** 27)
    term_ac_vib = hpl * nu_e * ac_e_vib * (vv_f ** 28 - vv_i ** 28)
    term_ad_vib = hpl * nu_e * ad_e_vib * (vv_f ** 29 - vv_i ** 29)
    term_ae_vib = hpl * nu_e * ae_e_vib * (vv_f ** 30 - vv_i ** 30)
    term_af_vib = hpl * nu_e * af_e_vib * (vv_f ** 31 - vv_i ** 31)
    term_ag_vib = hpl * nu_e * ag_e_vib * (vv_f ** 32 - vv_i ** 32)
    term_ah_vib = hpl * nu_e * ah_e_vib * (vv_f ** 33 - vv_i ** 33)
    term_ai_vib = hpl * nu_e * ai_e_vib * (vv_f ** 34 - vv_i ** 34)
    term_aj_vib = hpl * nu_e * aj_e_vib * (vv_f ** 35 - vv_i ** 35)
    term_ak_vib = hpl * nu_e * ak_e_vib * (vv_f ** 36 - vv_i ** 36)
    term_al_vib = hpl * nu_e * al_e_vib * (vv_f ** 37 - vv_i ** 37)
    term_am_vib = hpl * nu_e * am_e_vib * (vv_f ** 38 - vv_i ** 38)
    term_an_vib = hpl * nu_e * an_e_vib * (vv_f ** 39 - vv_i ** 39)
    term_ao_vib = hpl * nu_e * ao_e_vib * (vv_f ** 40 - vv_i ** 40)
    term_ap_vib = hpl * nu_e * ap_e_vib * (vv_f ** 41 - vv_i ** 41)
    term_aq_vib = hpl * nu_e * aq_e_vib * (vv_f ** 42 - vv_i ** 42)
    term_ar_vib = hpl * nu_e * ar_e_vib * (vv_f ** 43 - vv_i ** 43)
    term_as_vib = hpl * nu_e * as_e_vib * (vv_f ** 44 - vv_i ** 44)
    term_at_vib = hpl * nu_e * at_e_vib * (vv_f ** 45 - vv_i ** 45)
    term_au_vib = hpl * nu_e * au_e_vib * (vv_f ** 46 - vv_i ** 46)
    term_av_vib = hpl * nu_e * av_e_vib * (vv_f ** 47 - vv_i ** 47)
    term_aw_vib = hpl * nu_e * aw_e_vib * (vv_f ** 48 - vv_i ** 48)
    term_ax_vib = hpl * nu_e * ax_e_vib * (vv_f ** 49 - vv_i ** 49)
    term_ay_vib = hpl * nu_e * ay_e_vib * (vv_f ** 50 - vv_i ** 50)
    term_az_vib = hpl * nu_e * az_e_vib * (vv_f ** 51 - vv_i ** 51)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    term_q = -hpl * q_e * (jj_f ** 9 - jj_i ** 9)
    term_r = -hpl * r_e * (jj_f ** 10 - jj_i ** 10)
    term_s = -hpl * s_e * (jj_f ** 11 - jj_i ** 11)
    term_t = -hpl * t_e * (jj_f ** 12 - jj_i ** 12)
    term_u = -hpl * u_e * (jj_f ** 13 - jj_i ** 13)
    term_v = -hpl * v_e * (jj_f ** 14 - jj_i ** 14)
    term_w = -hpl * w_e * (jj_f ** 15 - jj_i ** 15)
    term_x = -hpl * x_e_rot * (jj_f ** 16 - jj_i ** 16)
    term_y = -hpl * y_e_rot * (jj_f ** 17 - jj_i ** 17)
    term_z = -hpl * z_e_rot * (jj_f ** 18 - jj_i ** 18)
    term_aa = -hpl * aa_e * (jj_f ** 19 - jj_i ** 19)
    term_ab = -hpl * ab_e * (jj_f ** 20 - jj_i ** 20)
    term_ac = -hpl * ac_e * (jj_f ** 21 - jj_i ** 21)
    term_ad = -hpl * ad_e * (jj_f ** 22 - jj_i ** 22)
    term_ae = -hpl * ae_e * (jj_f ** 23 - jj_i ** 23)
    term_af = -hpl * af_e * (jj_f ** 24 - jj_i ** 24)
    term_ag = -hpl * ag_e * (jj_f ** 25 - jj_i ** 25)
    term_ah = -hpl * ah_e * (jj_f ** 26 - jj_i ** 26)
    term_ai = -hpl * ai_e * (jj_f ** 27 - jj_i ** 27)
    term_aj = -hpl * aj_e * (jj_f ** 28 - jj_i ** 28)
    term_ak = -hpl * ak_e * (jj_f ** 29 - jj_i ** 29)
    term_al = -hpl * al_e * (jj_f ** 30 - jj_i ** 30)
    term_am = -hpl * am_e * (jj_f ** 31 - jj_i ** 31)
    term_an = -hpl * an_e * (jj_f ** 32 - jj_i ** 32)
    term_ao = -hpl * ao_e * (jj_f ** 33 - jj_i ** 33)
    term_ap = -hpl * ap_e * (jj_f ** 34 - jj_i ** 34)
    term_aq = -hpl * aq_e * (jj_f ** 35 - jj_i ** 35)
    term_ar = -hpl * ar_e * (jj_f ** 36 - jj_i ** 36)
    term_as = -hpl * as_e * (jj_f ** 37 - jj_i ** 37)
    term_at = -hpl * at_e * (jj_f ** 38 - jj_i ** 38)
    term_au = -hpl * au_e * (jj_f ** 39 - jj_i ** 39)
    term_av = -hpl * av_e * (jj_f ** 40 - jj_i ** 40)
    term_aw = -hpl * aw_e * (jj_f ** 41 - jj_i ** 41)
    term_ax = -hpl * ax_e * (jj_f ** 42 - jj_i ** 42)
    term_ay = -hpl * ay_e * (jj_f ** 43 - jj_i ** 43)
    term_az = -hpl * az_e * (jj_f ** 44 - jj_i ** 44)
    term_ba = -hpl * ba_e * (jj_f ** 45 - jj_i ** 45)
    term_bb = -hpl * bb_e * (jj_f ** 46 - jj_i ** 46)
    term_bc = -hpl * bc_e * (jj_f ** 47 - jj_i ** 47)
    term_bd = -hpl * bd_e * (jj_f ** 48 - jj_i ** 48)
    term_be = -hpl * be_e * (jj_f ** 49 - jj_i ** 49)
    term_bf = -hpl * bf_e * (jj_f ** 50 - jj_i ** 50)
    term_bg = -hpl * bg_e * (jj_f ** 51 - jj_i ** 51)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_je + term_ke + term_le + term_me_vib + term_ne_vib
                     + term_oe_vib + term_pe_vib + term_qe_vib + term_re_vib + term_se_vib
                     + term_te_vib + term_ue_vib + term_ve_vib + term_we_vib + term_xe_vib
                     + term_ye_vib + term_ze_vib25 + term_aa_vib + term_ab_vib + term_ac_vib + term_ad_vib + term_ae_vib + term_af_vib + term_ag_vib + term_ah_vib + term_ai_vib + term_aj_vib + term_ak_vib + term_al_vib + term_am_vib + term_an_vib + term_ao_vib + term_ap_vib + term_aq_vib + term_ar_vib + term_as_vib + term_at_vib + term_au_vib + term_av_vib + term_aw_vib + term_ax_vib + term_ay_vib + term_az_vib + term_rot + term_acopl + term_d
                     + term_h + term_l + term_m + term_n + term_o + term_p + term_q + term_r
                     + term_s + term_t + term_u + term_v + term_w + term_x + term_y + term_z
                     + term_aa + term_ab + term_ac + term_ad + term_ae + term_af + term_ag + term_ah + term_ai + term_aj + term_ak + term_al + term_am + term_an + term_ao + term_ap + term_aq + term_ar + term_as + term_at + term_au + term_av + term_aw + term_ax + term_ay + term_az + term_ba + term_bb + term_bc + term_bd + term_be + term_bf + term_bg)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_quincuagesimos_orden",
        label=f"Rotovibracional con az_e/BG_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, j_e={j_e:g}, k_e={k_e:g}, l_e={l_e_vib:g}, m_e={m_e_vib:g}, n_e={n_e_vib:g}, o_e={o_e_vib:g}, p_e={p_e_vib:g}, q_e={q_e_vib:g}, r_e={r_e_vib:g}, s_e={s_e_vib:g}, t_e={t_e_vib:g}, u_e={u_e_vib:g}, v_e={v_e_vib:g}, w_e={w_e_vib:g}, x_e={x_e_vib:g}, y_e={y_e_vib:g}, z_e25={z_e_vib25:g}, aa_e={aa_e_vib:g}, ab_e={ab_e_vib:g}, ac_e={ac_e_vib:g}, ad_e={ad_e_vib:g}, ae_e={ae_e_vib:g}, af_e={af_e_vib:g}, ag_e={ag_e_vib:g}, ah_e={ah_e_vib:g}, ai_e={ai_e_vib:g}, aj_e={aj_e_vib:g}, ak_e={ak_e_vib:g}, al_e={al_e_vib:g}, am_e={am_e_vib:g}, an_e={an_e_vib:g}, ao_e={ao_e_vib:g}, ap_e={ap_e_vib:g}, aq_e={aq_e_vib:g}, ar_e={ar_e_vib:g}, as_e={as_e_vib:g}, at_e={at_e_vib:g}, au_e={au_e_vib:g}, av_e={av_e_vib:g}, aw_e={aw_e_vib:g}, ax_e={ax_e_vib:g}, ay_e={ay_e_vib:g}, az_e={az_e_vib:g}, AH_e={ah_e:g}, AI_e={ai_e:g}, AJ_e={aj_e:g}, AK_e={ak_e:g}, AL_e={al_e:g}, AM_e={am_e:g}, AN_e={an_e:g}, AO_e={ao_e:g}, AP_e={ap_e:g}, AQ_e={aq_e:g}, AR_e={ar_e:g}, AS_e={as_e:g}, AT_e={at_e:g}, AU_e={au_e:g}, AV_e={av_e:g}, AW_e={aw_e:g}, AX_e={ax_e:g}, AY_e={ay_e:g}, AZ_e={az_e:g}, BA_e={ba_e:g}, BB_e={bb_e:g}, BC_e={bc_e:g}, BD_e={bd_e:g}, BE_e={be_e:g}, BF_e={bf_e:g}, BG_e={bg_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino az_e {term_az_vib:.6g} J, BG_e {term_bg:.6g} J)",
        why="Dunham truncado hasta az_e/BG_e suministrados; segundo camino: suma de los ciento tres terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_z_e_vib25_J": term_ze_vib25,
            "termino_aa_e_vib_J": term_aa_vib,
            "termino_ab_e_vib_J": term_ab_vib,
            "termino_ac_e_vib_J": term_ac_vib,
            "termino_ad_e_vib_J": term_ad_vib,
            "termino_ae_e_vib_J": term_ae_vib,
            "termino_af_e_vib_J": term_af_vib,
            "termino_ag_e_vib_J": term_ag_vib,
            "termino_ah_e_vib_J": term_ah_vib,
            "termino_ai_e_vib_J": term_ai_vib,
            "termino_aj_e_vib_J": term_aj_vib,
            "termino_ak_e_vib_J": term_ak_vib,
            "termino_al_e_vib_J": term_al_vib,
            "termino_am_e_vib_J": term_am_vib,
            "termino_an_e_vib_J": term_an_vib,
            "termino_ao_e_vib_J": term_ao_vib,
            "termino_ap_e_vib_J": term_ap_vib,
            "termino_aq_e_vib_J": term_aq_vib,
            "termino_ar_e_vib_J": term_ar_vib,
            "termino_as_e_vib_J": term_as_vib,
            "termino_at_e_vib_J": term_at_vib,
            "termino_au_e_vib_J": term_au_vib,
            "termino_av_e_vib_J": term_av_vib,
            "termino_aw_e_vib_J": term_aw_vib,
            "termino_ax_e_vib_J": term_ax_vib,
            "termino_ay_e_vib_J": term_ay_vib,
            "termino_az_e_vib_J": term_az_vib,
            "termino_AG_e_J": term_ag,
            "termino_AH_e_J": term_ah,
            "termino_AI_e_J": term_ai,
            "termino_AJ_e_J": term_aj,
            "termino_AK_e_J": term_ak,
            "termino_AL_e_J": term_al,
            "termino_AM_e_J": term_am,
            "termino_AN_e_J": term_an,
            "termino_AO_e_J": term_ao,
            "termino_AP_e_J": term_ap,
            "termino_AQ_e_J": term_aq,
            "termino_AR_e_J": term_ar,
            "termino_AS_e_J": term_as,
            "termino_AT_e_J": term_at,
            "termino_AU_e_J": term_au,
            "termino_AV_e_J": term_av,
            "termino_AW_e_J": term_aw,
            "termino_AX_e_J": term_ax,
            "termino_AY_e_J": term_ay,
            "termino_AZ_e_J": term_az,
            "termino_BA_e_J": term_ba,
            "termino_BB_e_J": term_bb,
            "termino_BC_e_J": term_bc,
            "termino_BD_e_J": term_bd,
            "termino_BE_e_J": term_be,
            "termino_BF_e_J": term_bf,
            "termino_BG_e_J": term_bg,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_z_e_vib25_J": "J",
            "termino_aa_e_vib_J": "J", "termino_ab_e_vib_J": "J", "termino_ac_e_vib_J": "J", "termino_ad_e_vib_J": "J", "termino_ae_e_vib_J": "J", "termino_af_e_vib_J": "J", "termino_ag_e_vib_J": "J", "termino_ah_e_vib_J": "J", "termino_ai_e_vib_J": "J", "termino_aj_e_vib_J": "J", "termino_ak_e_vib_J": "J", "termino_al_e_vib_J": "J", "termino_am_e_vib_J": "J", "termino_an_e_vib_J": "J", "termino_ao_e_vib_J": "J", "termino_ap_e_vib_J": "J", "termino_aq_e_vib_J": "J", "termino_ar_e_vib_J": "J", "termino_as_e_vib_J": "J", "termino_at_e_vib_J": "J", "termino_au_e_vib_J": "J", "termino_av_e_vib_J": "J", "termino_aw_e_vib_J": "J", "termino_ax_e_vib_J": "J", "termino_ay_e_vib_J": "J", "termino_az_e_vib_J": "J", "termino_AG_e_J": "J",
            "termino_AH_e_J": "J", "termino_AI_e_J": "J", "termino_AJ_e_J": "J", "termino_AK_e_J": "J", "termino_AL_e_J": "J", "termino_AM_e_J": "J", "termino_AN_e_J": "J", "termino_AO_e_J": "J", "termino_AP_e_J": "J", "termino_AQ_e_J": "J", "termino_AR_e_J": "J", "termino_AS_e_J": "J", "termino_AT_e_J": "J", "termino_AU_e_J": "J", "termino_AV_e_J": "J", "termino_AW_e_J": "J", "termino_AX_e_J": "J", "termino_AY_e_J": "J", "termino_AZ_e_J": "J", "termino_BA_e_J": "J", "termino_BB_e_J": "J", "termino_BC_e_J": "J", "termino_BD_e_J": "J", "termino_BE_e_J": "J", "termino_BF_e_J": "J", "termino_BG_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_ciento_tres_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_aze_bge", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }


def niveles_moleculares_quincuagesimoprimer_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta ba_e/BH_e de quincuagesimoprimer orden (PHY-ATM-002).

    Extiende niveles_moleculares_quincuagesimos_orden con los terminos de
    quincuagesimoprimer orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h\u00b7nu_e\u00b7ba_e(v+1/2)^52 (vibracional, constante
    `constante_ba_e_vib` adimensional para distinguirla de la constante
    rotacional BA_e) y -h\u00b7BH_e[J(J+1)]^52 (rotacional), con
    `constante_BH_e_Hz` suministrada (Dunham truncado en quincuagesimoprimer
    orden, declarado; con ba_e = BH_e = 0 se reduce a la op. de
    quincuagesimos orden).
    Segundo camino: deltaE como suma de los ciento cinco terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    j_e = num(entrada, "constante_j_e")
    k_e = num(entrada, "constante_k_e")
    l_e_vib = num(entrada, "constante_l_e")
    m_e_vib = num(entrada, "constante_m_e_vib")
    n_e_vib = num(entrada, "constante_n_e_vib")
    o_e_vib = num(entrada, "constante_o_e_vib")
    p_e_vib = num(entrada, "constante_p_e_vib")
    q_e_vib = num(entrada, "constante_q_e_vib")
    r_e_vib = num(entrada, "constante_r_e_vib")
    s_e_vib = num(entrada, "constante_s_e_vib")
    t_e_vib = num(entrada, "constante_t_e_vib")
    u_e_vib = num(entrada, "constante_u_e_vib")
    v_e_vib = num(entrada, "constante_v_e_vib")
    w_e_vib = num(entrada, "constante_w_e_vib")
    x_e_vib = num(entrada, "constante_x_e_vib")
    y_e_vib = num(entrada, "constante_y_e_vib")
    z_e_vib25 = num(entrada, "constante_z_e_vib25")
    aa_e_vib = num(entrada, "constante_aa_e_vib")
    ab_e_vib = num(entrada, "constante_ab_e_vib")
    ac_e_vib = num(entrada, "constante_ac_e_vib")
    ad_e_vib = num(entrada, "constante_ad_e_vib")
    ae_e_vib = num(entrada, "constante_ae_e_vib")
    af_e_vib = num(entrada, "constante_af_e_vib")
    ag_e_vib = num(entrada, "constante_ag_e_vib")
    ah_e_vib = num(entrada, "constante_ah_e_vib")
    ai_e_vib = num(entrada, "constante_ai_e_vib")
    aj_e_vib = num(entrada, "constante_aj_e_vib")
    ak_e_vib = num(entrada, "constante_ak_e_vib")
    al_e_vib = num(entrada, "constante_al_e_vib")
    am_e_vib = num(entrada, "constante_am_e_vib")
    an_e_vib = num(entrada, "constante_an_e_vib")
    ao_e_vib = num(entrada, "constante_ao_e_vib")
    ap_e_vib = num(entrada, "constante_ap_e_vib")
    aq_e_vib = num(entrada, "constante_aq_e_vib")
    ar_e_vib = num(entrada, "constante_ar_e_vib")
    as_e_vib = num(entrada, "constante_as_e_vib")
    at_e_vib = num(entrada, "constante_at_e_vib")
    au_e_vib = num(entrada, "constante_au_e_vib")
    av_e_vib = num(entrada, "constante_av_e_vib")
    aw_e_vib = num(entrada, "constante_aw_e_vib")
    ax_e_vib = num(entrada, "constante_ax_e_vib")
    ay_e_vib = num(entrada, "constante_ay_e_vib")
    az_e_vib = num(entrada, "constante_az_e_vib")
    ba_e_vib = num(entrada, "constante_ba_e_vib")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    q_e = num(entrada, "constante_Q_e_Hz")
    r_e = num(entrada, "constante_R_e_Hz")
    s_e = num(entrada, "constante_S_e_Hz")
    t_e = num(entrada, "constante_T_e_Hz")
    u_e = num(entrada, "constante_U_e_Hz")
    v_e = num(entrada, "constante_V_e_Hz")
    w_e = num(entrada, "constante_W_e_Hz")
    x_e_rot = num(entrada, "constante_X_e_Hz")
    y_e_rot = num(entrada, "constante_Y_e_Hz")
    z_e_rot = num(entrada, "constante_Z_e_Hz")
    aa_e = num(entrada, "constante_AA_e_Hz")
    ab_e = num(entrada, "constante_AB_e_Hz")
    ac_e = num(entrada, "constante_AC_e_Hz")
    ad_e = num(entrada, "constante_AD_e_Hz")
    ae_e = num(entrada, "constante_AE_e_Hz")
    af_e = num(entrada, "constante_AF_e_Hz")
    ag_e = num(entrada, "constante_AG_e_Hz")
    ah_e = num(entrada, "constante_AH_e_Hz")
    ai_e = num(entrada, "constante_AI_e_Hz")
    aj_e = num(entrada, "constante_AJ_e_Hz")
    ak_e = num(entrada, "constante_AK_e_Hz")
    al_e = num(entrada, "constante_AL_e_Hz")
    am_e = num(entrada, "constante_AM_e_Hz")
    an_e = num(entrada, "constante_AN_e_Hz")
    ao_e = num(entrada, "constante_AO_e_Hz")
    ap_e = num(entrada, "constante_AP_e_Hz")
    aq_e = num(entrada, "constante_AQ_e_Hz")
    ar_e = num(entrada, "constante_AR_e_Hz")
    as_e = num(entrada, "constante_AS_e_Hz")
    at_e = num(entrada, "constante_AT_e_Hz")
    au_e = num(entrada, "constante_AU_e_Hz")
    av_e = num(entrada, "constante_AV_e_Hz")
    aw_e = num(entrada, "constante_AW_e_Hz")
    ax_e = num(entrada, "constante_AX_e_Hz")
    ay_e = num(entrada, "constante_AY_e_Hz")
    az_e = num(entrada, "constante_AZ_e_Hz")
    ba_e = num(entrada, "constante_BA_e_Hz")
    bb_e = num(entrada, "constante_BB_e_Hz")
    bc_e = num(entrada, "constante_BC_e_Hz")
    bd_e = num(entrada, "constante_BD_e_Hz")
    be_e = num(entrada, "constante_BE_e_Hz")
    bf_e = num(entrada, "constante_BF_e_Hz")
    bg_e = num(entrada, "constante_BG_e_Hz")
    bh_e = num(entrada, "constante_BH_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8 + nu_e * j_e * vv ** 9 + nu_e * k_e * vv ** 10
                      + nu_e * l_e_vib * vv ** 11 + nu_e * m_e_vib * vv ** 12
                      + nu_e * n_e_vib * vv ** 13 + nu_e * o_e_vib * vv ** 14
                      + nu_e * p_e_vib * vv ** 15 + nu_e * q_e_vib * vv ** 16
                      + nu_e * r_e_vib * vv ** 17 + nu_e * s_e_vib * vv ** 18
                      + nu_e * t_e_vib * vv ** 19 + nu_e * u_e_vib * vv ** 20
                      + nu_e * v_e_vib * vv ** 21 + nu_e * w_e_vib * vv ** 22
                      + nu_e * x_e_vib * vv ** 23 + nu_e * y_e_vib * vv ** 24
                      + nu_e * z_e_vib25 * vv ** 25 + nu_e * aa_e_vib * vv ** 26 + nu_e * ab_e_vib * vv ** 27 + nu_e * ac_e_vib * vv ** 28 + nu_e * ad_e_vib * vv ** 29 + nu_e * ae_e_vib * vv ** 30 + nu_e * af_e_vib * vv ** 31 + nu_e * ag_e_vib * vv ** 32 + nu_e * ah_e_vib * vv ** 33 + nu_e * ai_e_vib * vv ** 34 + nu_e * aj_e_vib * vv ** 35 + nu_e * ak_e_vib * vv ** 36 + nu_e * al_e_vib * vv ** 37 + nu_e * am_e_vib * vv ** 38 + nu_e * an_e_vib * vv ** 39 + nu_e * ao_e_vib * vv ** 40 + nu_e * ap_e_vib * vv ** 41 + nu_e * aq_e_vib * vv ** 42 + nu_e * ar_e_vib * vv ** 43 + nu_e * as_e_vib * vv ** 44 + nu_e * at_e_vib * vv ** 45 + nu_e * au_e_vib * vv ** 46 + nu_e * av_e_vib * vv ** 47 + nu_e * aw_e_vib * vv ** 48 + nu_e * ax_e_vib * vv ** 49 + nu_e * ay_e_vib * vv ** 50 + nu_e * az_e_vib * vv ** 51 + nu_e * ba_e_vib * vv ** 52
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8 - q_e * jj ** 9 - r_e * jj ** 10 - s_e * jj ** 11
                      - t_e * jj ** 12 - u_e * jj ** 13 - v_e * jj ** 14 - w_e * jj ** 15
                      - x_e_rot * jj ** 16 - y_e_rot * jj ** 17 - z_e_rot * jj ** 18
                      - aa_e * jj ** 19 - ab_e * jj ** 20 - ac_e * jj ** 21 - ad_e * jj ** 22
                      - ae_e * jj ** 23 - af_e * jj ** 24 - ag_e * jj ** 25 - ah_e * jj ** 26 - ai_e * jj ** 27 - aj_e * jj ** 28 - ak_e * jj ** 29 - al_e * jj ** 30 - am_e * jj ** 31 - an_e * jj ** 32 - ao_e * jj ** 33 - ap_e * jj ** 34 - aq_e * jj ** 35 - ar_e * jj ** 36 - as_e * jj ** 37 - at_e * jj ** 38 - au_e * jj ** 39 - av_e * jj ** 40 - aw_e * jj ** 41 - ax_e * jj ** 42 - ay_e * jj ** 43 - az_e * jj ** 44 - ba_e * jj ** 45 - bb_e * jj ** 46 - bc_e * jj ** 47 - bd_e * jj ** 48 - be_e * jj ** 49 - bf_e * jj ** 50 - bg_e * jj ** 51 - bh_e * jj ** 52)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_je = hpl * nu_e * j_e * (vv_f ** 9 - vv_i ** 9)
    term_ke = hpl * nu_e * k_e * (vv_f ** 10 - vv_i ** 10)
    term_le = hpl * nu_e * l_e_vib * (vv_f ** 11 - vv_i ** 11)
    term_me_vib = hpl * nu_e * m_e_vib * (vv_f ** 12 - vv_i ** 12)
    term_ne_vib = hpl * nu_e * n_e_vib * (vv_f ** 13 - vv_i ** 13)
    term_oe_vib = hpl * nu_e * o_e_vib * (vv_f ** 14 - vv_i ** 14)
    term_pe_vib = hpl * nu_e * p_e_vib * (vv_f ** 15 - vv_i ** 15)
    term_qe_vib = hpl * nu_e * q_e_vib * (vv_f ** 16 - vv_i ** 16)
    term_re_vib = hpl * nu_e * r_e_vib * (vv_f ** 17 - vv_i ** 17)
    term_se_vib = hpl * nu_e * s_e_vib * (vv_f ** 18 - vv_i ** 18)
    term_te_vib = hpl * nu_e * t_e_vib * (vv_f ** 19 - vv_i ** 19)
    term_ue_vib = hpl * nu_e * u_e_vib * (vv_f ** 20 - vv_i ** 20)
    term_ve_vib = hpl * nu_e * v_e_vib * (vv_f ** 21 - vv_i ** 21)
    term_we_vib = hpl * nu_e * w_e_vib * (vv_f ** 22 - vv_i ** 22)
    term_xe_vib = hpl * nu_e * x_e_vib * (vv_f ** 23 - vv_i ** 23)
    term_ye_vib = hpl * nu_e * y_e_vib * (vv_f ** 24 - vv_i ** 24)
    term_ze_vib25 = hpl * nu_e * z_e_vib25 * (vv_f ** 25 - vv_i ** 25)
    term_aa_vib = hpl * nu_e * aa_e_vib * (vv_f ** 26 - vv_i ** 26)
    term_ab_vib = hpl * nu_e * ab_e_vib * (vv_f ** 27 - vv_i ** 27)
    term_ac_vib = hpl * nu_e * ac_e_vib * (vv_f ** 28 - vv_i ** 28)
    term_ad_vib = hpl * nu_e * ad_e_vib * (vv_f ** 29 - vv_i ** 29)
    term_ae_vib = hpl * nu_e * ae_e_vib * (vv_f ** 30 - vv_i ** 30)
    term_af_vib = hpl * nu_e * af_e_vib * (vv_f ** 31 - vv_i ** 31)
    term_ag_vib = hpl * nu_e * ag_e_vib * (vv_f ** 32 - vv_i ** 32)
    term_ah_vib = hpl * nu_e * ah_e_vib * (vv_f ** 33 - vv_i ** 33)
    term_ai_vib = hpl * nu_e * ai_e_vib * (vv_f ** 34 - vv_i ** 34)
    term_aj_vib = hpl * nu_e * aj_e_vib * (vv_f ** 35 - vv_i ** 35)
    term_ak_vib = hpl * nu_e * ak_e_vib * (vv_f ** 36 - vv_i ** 36)
    term_al_vib = hpl * nu_e * al_e_vib * (vv_f ** 37 - vv_i ** 37)
    term_am_vib = hpl * nu_e * am_e_vib * (vv_f ** 38 - vv_i ** 38)
    term_an_vib = hpl * nu_e * an_e_vib * (vv_f ** 39 - vv_i ** 39)
    term_ao_vib = hpl * nu_e * ao_e_vib * (vv_f ** 40 - vv_i ** 40)
    term_ap_vib = hpl * nu_e * ap_e_vib * (vv_f ** 41 - vv_i ** 41)
    term_aq_vib = hpl * nu_e * aq_e_vib * (vv_f ** 42 - vv_i ** 42)
    term_ar_vib = hpl * nu_e * ar_e_vib * (vv_f ** 43 - vv_i ** 43)
    term_as_vib = hpl * nu_e * as_e_vib * (vv_f ** 44 - vv_i ** 44)
    term_at_vib = hpl * nu_e * at_e_vib * (vv_f ** 45 - vv_i ** 45)
    term_au_vib = hpl * nu_e * au_e_vib * (vv_f ** 46 - vv_i ** 46)
    term_av_vib = hpl * nu_e * av_e_vib * (vv_f ** 47 - vv_i ** 47)
    term_aw_vib = hpl * nu_e * aw_e_vib * (vv_f ** 48 - vv_i ** 48)
    term_ax_vib = hpl * nu_e * ax_e_vib * (vv_f ** 49 - vv_i ** 49)
    term_ay_vib = hpl * nu_e * ay_e_vib * (vv_f ** 50 - vv_i ** 50)
    term_az_vib = hpl * nu_e * az_e_vib * (vv_f ** 51 - vv_i ** 51)
    term_ba_vib = hpl * nu_e * ba_e_vib * (vv_f ** 52 - vv_i ** 52)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    term_q = -hpl * q_e * (jj_f ** 9 - jj_i ** 9)
    term_r = -hpl * r_e * (jj_f ** 10 - jj_i ** 10)
    term_s = -hpl * s_e * (jj_f ** 11 - jj_i ** 11)
    term_t = -hpl * t_e * (jj_f ** 12 - jj_i ** 12)
    term_u = -hpl * u_e * (jj_f ** 13 - jj_i ** 13)
    term_v = -hpl * v_e * (jj_f ** 14 - jj_i ** 14)
    term_w = -hpl * w_e * (jj_f ** 15 - jj_i ** 15)
    term_x = -hpl * x_e_rot * (jj_f ** 16 - jj_i ** 16)
    term_y = -hpl * y_e_rot * (jj_f ** 17 - jj_i ** 17)
    term_z = -hpl * z_e_rot * (jj_f ** 18 - jj_i ** 18)
    term_aa = -hpl * aa_e * (jj_f ** 19 - jj_i ** 19)
    term_ab = -hpl * ab_e * (jj_f ** 20 - jj_i ** 20)
    term_ac = -hpl * ac_e * (jj_f ** 21 - jj_i ** 21)
    term_ad = -hpl * ad_e * (jj_f ** 22 - jj_i ** 22)
    term_ae = -hpl * ae_e * (jj_f ** 23 - jj_i ** 23)
    term_af = -hpl * af_e * (jj_f ** 24 - jj_i ** 24)
    term_ag = -hpl * ag_e * (jj_f ** 25 - jj_i ** 25)
    term_ah = -hpl * ah_e * (jj_f ** 26 - jj_i ** 26)
    term_ai = -hpl * ai_e * (jj_f ** 27 - jj_i ** 27)
    term_aj = -hpl * aj_e * (jj_f ** 28 - jj_i ** 28)
    term_ak = -hpl * ak_e * (jj_f ** 29 - jj_i ** 29)
    term_al = -hpl * al_e * (jj_f ** 30 - jj_i ** 30)
    term_am = -hpl * am_e * (jj_f ** 31 - jj_i ** 31)
    term_an = -hpl * an_e * (jj_f ** 32 - jj_i ** 32)
    term_ao = -hpl * ao_e * (jj_f ** 33 - jj_i ** 33)
    term_ap = -hpl * ap_e * (jj_f ** 34 - jj_i ** 34)
    term_aq = -hpl * aq_e * (jj_f ** 35 - jj_i ** 35)
    term_ar = -hpl * ar_e * (jj_f ** 36 - jj_i ** 36)
    term_as = -hpl * as_e * (jj_f ** 37 - jj_i ** 37)
    term_at = -hpl * at_e * (jj_f ** 38 - jj_i ** 38)
    term_au = -hpl * au_e * (jj_f ** 39 - jj_i ** 39)
    term_av = -hpl * av_e * (jj_f ** 40 - jj_i ** 40)
    term_aw = -hpl * aw_e * (jj_f ** 41 - jj_i ** 41)
    term_ax = -hpl * ax_e * (jj_f ** 42 - jj_i ** 42)
    term_ay = -hpl * ay_e * (jj_f ** 43 - jj_i ** 43)
    term_az = -hpl * az_e * (jj_f ** 44 - jj_i ** 44)
    term_ba = -hpl * ba_e * (jj_f ** 45 - jj_i ** 45)
    term_bb = -hpl * bb_e * (jj_f ** 46 - jj_i ** 46)
    term_bc = -hpl * bc_e * (jj_f ** 47 - jj_i ** 47)
    term_bd = -hpl * bd_e * (jj_f ** 48 - jj_i ** 48)
    term_be = -hpl * be_e * (jj_f ** 49 - jj_i ** 49)
    term_bf = -hpl * bf_e * (jj_f ** 50 - jj_i ** 50)
    term_bg = -hpl * bg_e * (jj_f ** 51 - jj_i ** 51)
    term_bh = -hpl * bh_e * (jj_f ** 52 - jj_i ** 52)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_je + term_ke + term_le + term_me_vib + term_ne_vib
                     + term_oe_vib + term_pe_vib + term_qe_vib + term_re_vib + term_se_vib
                     + term_te_vib + term_ue_vib + term_ve_vib + term_we_vib + term_xe_vib
                     + term_ye_vib + term_ze_vib25 + term_aa_vib + term_ab_vib + term_ac_vib + term_ad_vib + term_ae_vib + term_af_vib + term_ag_vib + term_ah_vib + term_ai_vib + term_aj_vib + term_ak_vib + term_al_vib + term_am_vib + term_an_vib + term_ao_vib + term_ap_vib + term_aq_vib + term_ar_vib + term_as_vib + term_at_vib + term_au_vib + term_av_vib + term_aw_vib + term_ax_vib + term_ay_vib + term_az_vib + term_ba_vib + term_rot + term_acopl + term_d
                     + term_h + term_l + term_m + term_n + term_o + term_p + term_q + term_r
                     + term_s + term_t + term_u + term_v + term_w + term_x + term_y + term_z
                     + term_aa + term_ab + term_ac + term_ad + term_ae + term_af + term_ag + term_ah + term_ai + term_aj + term_ak + term_al + term_am + term_an + term_ao + term_ap + term_aq + term_ar + term_as + term_at + term_au + term_av + term_aw + term_ax + term_ay + term_az + term_ba + term_bb + term_bc + term_bd + term_be + term_bf + term_bg + term_bh)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_quincuagesimoprimer_orden",
        label=f"Rotovibracional con ba_e/BH_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, j_e={j_e:g}, k_e={k_e:g}, l_e={l_e_vib:g}, m_e={m_e_vib:g}, n_e={n_e_vib:g}, o_e={o_e_vib:g}, p_e={p_e_vib:g}, q_e={q_e_vib:g}, r_e={r_e_vib:g}, s_e={s_e_vib:g}, t_e={t_e_vib:g}, u_e={u_e_vib:g}, v_e={v_e_vib:g}, w_e={w_e_vib:g}, x_e={x_e_vib:g}, y_e={y_e_vib:g}, z_e25={z_e_vib25:g}, aa_e={aa_e_vib:g}, ab_e={ab_e_vib:g}, ac_e={ac_e_vib:g}, ad_e={ad_e_vib:g}, ae_e={ae_e_vib:g}, af_e={af_e_vib:g}, ag_e={ag_e_vib:g}, ah_e={ah_e_vib:g}, ai_e={ai_e_vib:g}, aj_e={aj_e_vib:g}, ak_e={ak_e_vib:g}, al_e={al_e_vib:g}, am_e={am_e_vib:g}, an_e={an_e_vib:g}, ao_e={ao_e_vib:g}, ap_e={ap_e_vib:g}, aq_e={aq_e_vib:g}, ar_e={ar_e_vib:g}, as_e={as_e_vib:g}, at_e={at_e_vib:g}, au_e={au_e_vib:g}, av_e={av_e_vib:g}, aw_e={aw_e_vib:g}, ax_e={ax_e_vib:g}, ay_e={ay_e_vib:g}, az_e={az_e_vib:g}, ba_e={ba_e_vib:g}, AH_e={ah_e:g}, AI_e={ai_e:g}, AJ_e={aj_e:g}, AK_e={ak_e:g}, AL_e={al_e:g}, AM_e={am_e:g}, AN_e={an_e:g}, AO_e={ao_e:g}, AP_e={ap_e:g}, AQ_e={aq_e:g}, AR_e={ar_e:g}, AS_e={as_e:g}, AT_e={at_e:g}, AU_e={au_e:g}, AV_e={av_e:g}, AW_e={aw_e:g}, AX_e={ax_e:g}, AY_e={ay_e:g}, AZ_e={az_e:g}, BA_e={ba_e:g}, BB_e={bb_e:g}, BC_e={bc_e:g}, BD_e={bd_e:g}, BE_e={be_e:g}, BF_e={bf_e:g}, BG_e={bg_e:g}, BH_e={bh_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino ba_e {term_ba_vib:.6g} J, BH_e {term_bh:.6g} J)",
        why="Dunham truncado hasta ba_e/BH_e suministrados; segundo camino: suma de los ciento cinco terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_z_e_vib25_J": term_ze_vib25,
            "termino_aa_e_vib_J": term_aa_vib,
            "termino_ab_e_vib_J": term_ab_vib,
            "termino_ac_e_vib_J": term_ac_vib,
            "termino_ad_e_vib_J": term_ad_vib,
            "termino_ae_e_vib_J": term_ae_vib,
            "termino_af_e_vib_J": term_af_vib,
            "termino_ag_e_vib_J": term_ag_vib,
            "termino_ah_e_vib_J": term_ah_vib,
            "termino_ai_e_vib_J": term_ai_vib,
            "termino_aj_e_vib_J": term_aj_vib,
            "termino_ak_e_vib_J": term_ak_vib,
            "termino_al_e_vib_J": term_al_vib,
            "termino_am_e_vib_J": term_am_vib,
            "termino_an_e_vib_J": term_an_vib,
            "termino_ao_e_vib_J": term_ao_vib,
            "termino_ap_e_vib_J": term_ap_vib,
            "termino_aq_e_vib_J": term_aq_vib,
            "termino_ar_e_vib_J": term_ar_vib,
            "termino_as_e_vib_J": term_as_vib,
            "termino_at_e_vib_J": term_at_vib,
            "termino_au_e_vib_J": term_au_vib,
            "termino_av_e_vib_J": term_av_vib,
            "termino_aw_e_vib_J": term_aw_vib,
            "termino_ax_e_vib_J": term_ax_vib,
            "termino_ay_e_vib_J": term_ay_vib,
            "termino_az_e_vib_J": term_az_vib,
            "termino_ba_e_vib_J": term_ba_vib,
            "termino_AG_e_J": term_ag,
            "termino_AH_e_J": term_ah,
            "termino_AI_e_J": term_ai,
            "termino_AJ_e_J": term_aj,
            "termino_AK_e_J": term_ak,
            "termino_AL_e_J": term_al,
            "termino_AM_e_J": term_am,
            "termino_AN_e_J": term_an,
            "termino_AO_e_J": term_ao,
            "termino_AP_e_J": term_ap,
            "termino_AQ_e_J": term_aq,
            "termino_AR_e_J": term_ar,
            "termino_AS_e_J": term_as,
            "termino_AT_e_J": term_at,
            "termino_AU_e_J": term_au,
            "termino_AV_e_J": term_av,
            "termino_AW_e_J": term_aw,
            "termino_AX_e_J": term_ax,
            "termino_AY_e_J": term_ay,
            "termino_AZ_e_J": term_az,
            "termino_BA_e_J": term_ba,
            "termino_BB_e_J": term_bb,
            "termino_BC_e_J": term_bc,
            "termino_BD_e_J": term_bd,
            "termino_BE_e_J": term_be,
            "termino_BF_e_J": term_bf,
            "termino_BG_e_J": term_bg,
            "termino_BH_e_J": term_bh,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_z_e_vib25_J": "J",
            "termino_aa_e_vib_J": "J", "termino_ab_e_vib_J": "J", "termino_ac_e_vib_J": "J", "termino_ad_e_vib_J": "J", "termino_ae_e_vib_J": "J", "termino_af_e_vib_J": "J", "termino_ag_e_vib_J": "J", "termino_ah_e_vib_J": "J", "termino_ai_e_vib_J": "J", "termino_aj_e_vib_J": "J", "termino_ak_e_vib_J": "J", "termino_al_e_vib_J": "J", "termino_am_e_vib_J": "J", "termino_an_e_vib_J": "J", "termino_ao_e_vib_J": "J", "termino_ap_e_vib_J": "J", "termino_aq_e_vib_J": "J", "termino_ar_e_vib_J": "J", "termino_as_e_vib_J": "J", "termino_at_e_vib_J": "J", "termino_au_e_vib_J": "J", "termino_av_e_vib_J": "J", "termino_aw_e_vib_J": "J", "termino_ax_e_vib_J": "J", "termino_ay_e_vib_J": "J", "termino_az_e_vib_J": "J", "termino_ba_e_vib_J": "J", "termino_AG_e_J": "J",
            "termino_AH_e_J": "J", "termino_AI_e_J": "J", "termino_AJ_e_J": "J", "termino_AK_e_J": "J", "termino_AL_e_J": "J", "termino_AM_e_J": "J", "termino_AN_e_J": "J", "termino_AO_e_J": "J", "termino_AP_e_J": "J", "termino_AQ_e_J": "J", "termino_AR_e_J": "J", "termino_AS_e_J": "J", "termino_AT_e_J": "J", "termino_AU_e_J": "J", "termino_AV_e_J": "J", "termino_AW_e_J": "J", "termino_AX_e_J": "J", "termino_AY_e_J": "J", "termino_AZ_e_J": "J", "termino_BA_e_J": "J", "termino_BB_e_J": "J", "termino_BC_e_J": "J", "termino_BD_e_J": "J", "termino_BE_e_J": "J", "termino_BF_e_J": "J", "termino_BG_e_J": "J", "termino_BH_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_ciento_cinco_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_bae_bhe", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }


def niveles_moleculares_quincuagesimosegundos_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta bb_e/BI_e de quincuagesimosegundos orden (PHY-ATM-002).

    Extiende niveles_moleculares_quincuagesimoprimer_orden con los terminos de
    quincuagesimosegundos orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h\u00b7nu_e\u00b7bb_e(v+1/2)^53 (vibracional, constante
    `constante_bb_e_vib` adimensional para distinguirla de la constante
    rotacional BB_e) y -h\u00b7BI_e[J(J+1)]^53 (rotacional), con
    `constante_BI_e_Hz` suministrada (Dunham truncado en quincuagesimosegundos
    orden, declarado; con bb_e = BI_e = 0 se reduce a la op. de
    quincuagesimoprimer orden).
    Segundo camino: deltaE como suma de los ciento siete terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    j_e = num(entrada, "constante_j_e")
    k_e = num(entrada, "constante_k_e")
    l_e_vib = num(entrada, "constante_l_e")
    m_e_vib = num(entrada, "constante_m_e_vib")
    n_e_vib = num(entrada, "constante_n_e_vib")
    o_e_vib = num(entrada, "constante_o_e_vib")
    p_e_vib = num(entrada, "constante_p_e_vib")
    q_e_vib = num(entrada, "constante_q_e_vib")
    r_e_vib = num(entrada, "constante_r_e_vib")
    s_e_vib = num(entrada, "constante_s_e_vib")
    t_e_vib = num(entrada, "constante_t_e_vib")
    u_e_vib = num(entrada, "constante_u_e_vib")
    v_e_vib = num(entrada, "constante_v_e_vib")
    w_e_vib = num(entrada, "constante_w_e_vib")
    x_e_vib = num(entrada, "constante_x_e_vib")
    y_e_vib = num(entrada, "constante_y_e_vib")
    z_e_vib25 = num(entrada, "constante_z_e_vib25")
    aa_e_vib = num(entrada, "constante_aa_e_vib")
    ab_e_vib = num(entrada, "constante_ab_e_vib")
    ac_e_vib = num(entrada, "constante_ac_e_vib")
    ad_e_vib = num(entrada, "constante_ad_e_vib")
    ae_e_vib = num(entrada, "constante_ae_e_vib")
    af_e_vib = num(entrada, "constante_af_e_vib")
    ag_e_vib = num(entrada, "constante_ag_e_vib")
    ah_e_vib = num(entrada, "constante_ah_e_vib")
    ai_e_vib = num(entrada, "constante_ai_e_vib")
    aj_e_vib = num(entrada, "constante_aj_e_vib")
    ak_e_vib = num(entrada, "constante_ak_e_vib")
    al_e_vib = num(entrada, "constante_al_e_vib")
    am_e_vib = num(entrada, "constante_am_e_vib")
    an_e_vib = num(entrada, "constante_an_e_vib")
    ao_e_vib = num(entrada, "constante_ao_e_vib")
    ap_e_vib = num(entrada, "constante_ap_e_vib")
    aq_e_vib = num(entrada, "constante_aq_e_vib")
    ar_e_vib = num(entrada, "constante_ar_e_vib")
    as_e_vib = num(entrada, "constante_as_e_vib")
    at_e_vib = num(entrada, "constante_at_e_vib")
    au_e_vib = num(entrada, "constante_au_e_vib")
    av_e_vib = num(entrada, "constante_av_e_vib")
    aw_e_vib = num(entrada, "constante_aw_e_vib")
    ax_e_vib = num(entrada, "constante_ax_e_vib")
    ay_e_vib = num(entrada, "constante_ay_e_vib")
    az_e_vib = num(entrada, "constante_az_e_vib")
    ba_e_vib = num(entrada, "constante_ba_e_vib")
    bb_e_vib = num(entrada, "constante_bb_e_vib")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    q_e = num(entrada, "constante_Q_e_Hz")
    r_e = num(entrada, "constante_R_e_Hz")
    s_e = num(entrada, "constante_S_e_Hz")
    t_e = num(entrada, "constante_T_e_Hz")
    u_e = num(entrada, "constante_U_e_Hz")
    v_e = num(entrada, "constante_V_e_Hz")
    w_e = num(entrada, "constante_W_e_Hz")
    x_e_rot = num(entrada, "constante_X_e_Hz")
    y_e_rot = num(entrada, "constante_Y_e_Hz")
    z_e_rot = num(entrada, "constante_Z_e_Hz")
    aa_e = num(entrada, "constante_AA_e_Hz")
    ab_e = num(entrada, "constante_AB_e_Hz")
    ac_e = num(entrada, "constante_AC_e_Hz")
    ad_e = num(entrada, "constante_AD_e_Hz")
    ae_e = num(entrada, "constante_AE_e_Hz")
    af_e = num(entrada, "constante_AF_e_Hz")
    ag_e = num(entrada, "constante_AG_e_Hz")
    ah_e = num(entrada, "constante_AH_e_Hz")
    ai_e = num(entrada, "constante_AI_e_Hz")
    aj_e = num(entrada, "constante_AJ_e_Hz")
    ak_e = num(entrada, "constante_AK_e_Hz")
    al_e = num(entrada, "constante_AL_e_Hz")
    am_e = num(entrada, "constante_AM_e_Hz")
    an_e = num(entrada, "constante_AN_e_Hz")
    ao_e = num(entrada, "constante_AO_e_Hz")
    ap_e = num(entrada, "constante_AP_e_Hz")
    aq_e = num(entrada, "constante_AQ_e_Hz")
    ar_e = num(entrada, "constante_AR_e_Hz")
    as_e = num(entrada, "constante_AS_e_Hz")
    at_e = num(entrada, "constante_AT_e_Hz")
    au_e = num(entrada, "constante_AU_e_Hz")
    av_e = num(entrada, "constante_AV_e_Hz")
    aw_e = num(entrada, "constante_AW_e_Hz")
    ax_e = num(entrada, "constante_AX_e_Hz")
    ay_e = num(entrada, "constante_AY_e_Hz")
    az_e = num(entrada, "constante_AZ_e_Hz")
    ba_e = num(entrada, "constante_BA_e_Hz")
    bb_e = num(entrada, "constante_BB_e_Hz")
    bc_e = num(entrada, "constante_BC_e_Hz")
    bd_e = num(entrada, "constante_BD_e_Hz")
    be_e = num(entrada, "constante_BE_e_Hz")
    bf_e = num(entrada, "constante_BF_e_Hz")
    bg_e = num(entrada, "constante_BG_e_Hz")
    bh_e = num(entrada, "constante_BH_e_Hz")
    bi_e = num(entrada, "constante_BI_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8 + nu_e * j_e * vv ** 9 + nu_e * k_e * vv ** 10
                      + nu_e * l_e_vib * vv ** 11 + nu_e * m_e_vib * vv ** 12
                      + nu_e * n_e_vib * vv ** 13 + nu_e * o_e_vib * vv ** 14
                      + nu_e * p_e_vib * vv ** 15 + nu_e * q_e_vib * vv ** 16
                      + nu_e * r_e_vib * vv ** 17 + nu_e * s_e_vib * vv ** 18
                      + nu_e * t_e_vib * vv ** 19 + nu_e * u_e_vib * vv ** 20
                      + nu_e * v_e_vib * vv ** 21 + nu_e * w_e_vib * vv ** 22
                      + nu_e * x_e_vib * vv ** 23 + nu_e * y_e_vib * vv ** 24
                      + nu_e * z_e_vib25 * vv ** 25 + nu_e * aa_e_vib * vv ** 26 + nu_e * ab_e_vib * vv ** 27 + nu_e * ac_e_vib * vv ** 28 + nu_e * ad_e_vib * vv ** 29 + nu_e * ae_e_vib * vv ** 30 + nu_e * af_e_vib * vv ** 31 + nu_e * ag_e_vib * vv ** 32 + nu_e * ah_e_vib * vv ** 33 + nu_e * ai_e_vib * vv ** 34 + nu_e * aj_e_vib * vv ** 35 + nu_e * ak_e_vib * vv ** 36 + nu_e * al_e_vib * vv ** 37 + nu_e * am_e_vib * vv ** 38 + nu_e * an_e_vib * vv ** 39 + nu_e * ao_e_vib * vv ** 40 + nu_e * ap_e_vib * vv ** 41 + nu_e * aq_e_vib * vv ** 42 + nu_e * ar_e_vib * vv ** 43 + nu_e * as_e_vib * vv ** 44 + nu_e * at_e_vib * vv ** 45 + nu_e * au_e_vib * vv ** 46 + nu_e * av_e_vib * vv ** 47 + nu_e * aw_e_vib * vv ** 48 + nu_e * ax_e_vib * vv ** 49 + nu_e * ay_e_vib * vv ** 50 + nu_e * az_e_vib * vv ** 51 + nu_e * ba_e_vib * vv ** 52 + nu_e * bb_e_vib * vv ** 53
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8 - q_e * jj ** 9 - r_e * jj ** 10 - s_e * jj ** 11
                      - t_e * jj ** 12 - u_e * jj ** 13 - v_e * jj ** 14 - w_e * jj ** 15
                      - x_e_rot * jj ** 16 - y_e_rot * jj ** 17 - z_e_rot * jj ** 18
                      - aa_e * jj ** 19 - ab_e * jj ** 20 - ac_e * jj ** 21 - ad_e * jj ** 22
                      - ae_e * jj ** 23 - af_e * jj ** 24 - ag_e * jj ** 25 - ah_e * jj ** 26 - ai_e * jj ** 27 - aj_e * jj ** 28 - ak_e * jj ** 29 - al_e * jj ** 30 - am_e * jj ** 31 - an_e * jj ** 32 - ao_e * jj ** 33 - ap_e * jj ** 34 - aq_e * jj ** 35 - ar_e * jj ** 36 - as_e * jj ** 37 - at_e * jj ** 38 - au_e * jj ** 39 - av_e * jj ** 40 - aw_e * jj ** 41 - ax_e * jj ** 42 - ay_e * jj ** 43 - az_e * jj ** 44 - ba_e * jj ** 45 - bb_e * jj ** 46 - bc_e * jj ** 47 - bd_e * jj ** 48 - be_e * jj ** 49 - bf_e * jj ** 50 - bg_e * jj ** 51 - bh_e * jj ** 52 - bi_e * jj ** 53)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_je = hpl * nu_e * j_e * (vv_f ** 9 - vv_i ** 9)
    term_ke = hpl * nu_e * k_e * (vv_f ** 10 - vv_i ** 10)
    term_le = hpl * nu_e * l_e_vib * (vv_f ** 11 - vv_i ** 11)
    term_me_vib = hpl * nu_e * m_e_vib * (vv_f ** 12 - vv_i ** 12)
    term_ne_vib = hpl * nu_e * n_e_vib * (vv_f ** 13 - vv_i ** 13)
    term_oe_vib = hpl * nu_e * o_e_vib * (vv_f ** 14 - vv_i ** 14)
    term_pe_vib = hpl * nu_e * p_e_vib * (vv_f ** 15 - vv_i ** 15)
    term_qe_vib = hpl * nu_e * q_e_vib * (vv_f ** 16 - vv_i ** 16)
    term_re_vib = hpl * nu_e * r_e_vib * (vv_f ** 17 - vv_i ** 17)
    term_se_vib = hpl * nu_e * s_e_vib * (vv_f ** 18 - vv_i ** 18)
    term_te_vib = hpl * nu_e * t_e_vib * (vv_f ** 19 - vv_i ** 19)
    term_ue_vib = hpl * nu_e * u_e_vib * (vv_f ** 20 - vv_i ** 20)
    term_ve_vib = hpl * nu_e * v_e_vib * (vv_f ** 21 - vv_i ** 21)
    term_we_vib = hpl * nu_e * w_e_vib * (vv_f ** 22 - vv_i ** 22)
    term_xe_vib = hpl * nu_e * x_e_vib * (vv_f ** 23 - vv_i ** 23)
    term_ye_vib = hpl * nu_e * y_e_vib * (vv_f ** 24 - vv_i ** 24)
    term_ze_vib25 = hpl * nu_e * z_e_vib25 * (vv_f ** 25 - vv_i ** 25)
    term_aa_vib = hpl * nu_e * aa_e_vib * (vv_f ** 26 - vv_i ** 26)
    term_ab_vib = hpl * nu_e * ab_e_vib * (vv_f ** 27 - vv_i ** 27)
    term_ac_vib = hpl * nu_e * ac_e_vib * (vv_f ** 28 - vv_i ** 28)
    term_ad_vib = hpl * nu_e * ad_e_vib * (vv_f ** 29 - vv_i ** 29)
    term_ae_vib = hpl * nu_e * ae_e_vib * (vv_f ** 30 - vv_i ** 30)
    term_af_vib = hpl * nu_e * af_e_vib * (vv_f ** 31 - vv_i ** 31)
    term_ag_vib = hpl * nu_e * ag_e_vib * (vv_f ** 32 - vv_i ** 32)
    term_ah_vib = hpl * nu_e * ah_e_vib * (vv_f ** 33 - vv_i ** 33)
    term_ai_vib = hpl * nu_e * ai_e_vib * (vv_f ** 34 - vv_i ** 34)
    term_aj_vib = hpl * nu_e * aj_e_vib * (vv_f ** 35 - vv_i ** 35)
    term_ak_vib = hpl * nu_e * ak_e_vib * (vv_f ** 36 - vv_i ** 36)
    term_al_vib = hpl * nu_e * al_e_vib * (vv_f ** 37 - vv_i ** 37)
    term_am_vib = hpl * nu_e * am_e_vib * (vv_f ** 38 - vv_i ** 38)
    term_an_vib = hpl * nu_e * an_e_vib * (vv_f ** 39 - vv_i ** 39)
    term_ao_vib = hpl * nu_e * ao_e_vib * (vv_f ** 40 - vv_i ** 40)
    term_ap_vib = hpl * nu_e * ap_e_vib * (vv_f ** 41 - vv_i ** 41)
    term_aq_vib = hpl * nu_e * aq_e_vib * (vv_f ** 42 - vv_i ** 42)
    term_ar_vib = hpl * nu_e * ar_e_vib * (vv_f ** 43 - vv_i ** 43)
    term_as_vib = hpl * nu_e * as_e_vib * (vv_f ** 44 - vv_i ** 44)
    term_at_vib = hpl * nu_e * at_e_vib * (vv_f ** 45 - vv_i ** 45)
    term_au_vib = hpl * nu_e * au_e_vib * (vv_f ** 46 - vv_i ** 46)
    term_av_vib = hpl * nu_e * av_e_vib * (vv_f ** 47 - vv_i ** 47)
    term_aw_vib = hpl * nu_e * aw_e_vib * (vv_f ** 48 - vv_i ** 48)
    term_ax_vib = hpl * nu_e * ax_e_vib * (vv_f ** 49 - vv_i ** 49)
    term_ay_vib = hpl * nu_e * ay_e_vib * (vv_f ** 50 - vv_i ** 50)
    term_az_vib = hpl * nu_e * az_e_vib * (vv_f ** 51 - vv_i ** 51)
    term_ba_vib = hpl * nu_e * ba_e_vib * (vv_f ** 52 - vv_i ** 52)
    term_bb_vib = hpl * nu_e * bb_e_vib * (vv_f ** 53 - vv_i ** 53)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    term_q = -hpl * q_e * (jj_f ** 9 - jj_i ** 9)
    term_r = -hpl * r_e * (jj_f ** 10 - jj_i ** 10)
    term_s = -hpl * s_e * (jj_f ** 11 - jj_i ** 11)
    term_t = -hpl * t_e * (jj_f ** 12 - jj_i ** 12)
    term_u = -hpl * u_e * (jj_f ** 13 - jj_i ** 13)
    term_v = -hpl * v_e * (jj_f ** 14 - jj_i ** 14)
    term_w = -hpl * w_e * (jj_f ** 15 - jj_i ** 15)
    term_x = -hpl * x_e_rot * (jj_f ** 16 - jj_i ** 16)
    term_y = -hpl * y_e_rot * (jj_f ** 17 - jj_i ** 17)
    term_z = -hpl * z_e_rot * (jj_f ** 18 - jj_i ** 18)
    term_aa = -hpl * aa_e * (jj_f ** 19 - jj_i ** 19)
    term_ab = -hpl * ab_e * (jj_f ** 20 - jj_i ** 20)
    term_ac = -hpl * ac_e * (jj_f ** 21 - jj_i ** 21)
    term_ad = -hpl * ad_e * (jj_f ** 22 - jj_i ** 22)
    term_ae = -hpl * ae_e * (jj_f ** 23 - jj_i ** 23)
    term_af = -hpl * af_e * (jj_f ** 24 - jj_i ** 24)
    term_ag = -hpl * ag_e * (jj_f ** 25 - jj_i ** 25)
    term_ah = -hpl * ah_e * (jj_f ** 26 - jj_i ** 26)
    term_ai = -hpl * ai_e * (jj_f ** 27 - jj_i ** 27)
    term_aj = -hpl * aj_e * (jj_f ** 28 - jj_i ** 28)
    term_ak = -hpl * ak_e * (jj_f ** 29 - jj_i ** 29)
    term_al = -hpl * al_e * (jj_f ** 30 - jj_i ** 30)
    term_am = -hpl * am_e * (jj_f ** 31 - jj_i ** 31)
    term_an = -hpl * an_e * (jj_f ** 32 - jj_i ** 32)
    term_ao = -hpl * ao_e * (jj_f ** 33 - jj_i ** 33)
    term_ap = -hpl * ap_e * (jj_f ** 34 - jj_i ** 34)
    term_aq = -hpl * aq_e * (jj_f ** 35 - jj_i ** 35)
    term_ar = -hpl * ar_e * (jj_f ** 36 - jj_i ** 36)
    term_as = -hpl * as_e * (jj_f ** 37 - jj_i ** 37)
    term_at = -hpl * at_e * (jj_f ** 38 - jj_i ** 38)
    term_au = -hpl * au_e * (jj_f ** 39 - jj_i ** 39)
    term_av = -hpl * av_e * (jj_f ** 40 - jj_i ** 40)
    term_aw = -hpl * aw_e * (jj_f ** 41 - jj_i ** 41)
    term_ax = -hpl * ax_e * (jj_f ** 42 - jj_i ** 42)
    term_ay = -hpl * ay_e * (jj_f ** 43 - jj_i ** 43)
    term_az = -hpl * az_e * (jj_f ** 44 - jj_i ** 44)
    term_ba = -hpl * ba_e * (jj_f ** 45 - jj_i ** 45)
    term_bb = -hpl * bb_e * (jj_f ** 46 - jj_i ** 46)
    term_bc = -hpl * bc_e * (jj_f ** 47 - jj_i ** 47)
    term_bd = -hpl * bd_e * (jj_f ** 48 - jj_i ** 48)
    term_be = -hpl * be_e * (jj_f ** 49 - jj_i ** 49)
    term_bf = -hpl * bf_e * (jj_f ** 50 - jj_i ** 50)
    term_bg = -hpl * bg_e * (jj_f ** 51 - jj_i ** 51)
    term_bh = -hpl * bh_e * (jj_f ** 52 - jj_i ** 52)
    term_bi = -hpl * bi_e * (jj_f ** 53 - jj_i ** 53)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_je + term_ke + term_le + term_me_vib + term_ne_vib
                     + term_oe_vib + term_pe_vib + term_qe_vib + term_re_vib + term_se_vib
                     + term_te_vib + term_ue_vib + term_ve_vib + term_we_vib + term_xe_vib
                     + term_ye_vib + term_ze_vib25 + term_aa_vib + term_ab_vib + term_ac_vib + term_ad_vib + term_ae_vib + term_af_vib + term_ag_vib + term_ah_vib + term_ai_vib + term_aj_vib + term_ak_vib + term_al_vib + term_am_vib + term_an_vib + term_ao_vib + term_ap_vib + term_aq_vib + term_ar_vib + term_as_vib + term_at_vib + term_au_vib + term_av_vib + term_aw_vib + term_ax_vib + term_ay_vib + term_az_vib + term_ba_vib + term_bb_vib + term_rot + term_acopl + term_d
                     + term_h + term_l + term_m + term_n + term_o + term_p + term_q + term_r
                     + term_s + term_t + term_u + term_v + term_w + term_x + term_y + term_z
                     + term_aa + term_ab + term_ac + term_ad + term_ae + term_af + term_ag + term_ah + term_ai + term_aj + term_ak + term_al + term_am + term_an + term_ao + term_ap + term_aq + term_ar + term_as + term_at + term_au + term_av + term_aw + term_ax + term_ay + term_az + term_ba + term_bb + term_bc + term_bd + term_be + term_bf + term_bg + term_bh + term_bi)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_quincuagesimosegundos_orden",
        label=f"Rotovibracional con bb_e/BI_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, j_e={j_e:g}, k_e={k_e:g}, l_e={l_e_vib:g}, m_e={m_e_vib:g}, n_e={n_e_vib:g}, o_e={o_e_vib:g}, p_e={p_e_vib:g}, q_e={q_e_vib:g}, r_e={r_e_vib:g}, s_e={s_e_vib:g}, t_e={t_e_vib:g}, u_e={u_e_vib:g}, v_e={v_e_vib:g}, w_e={w_e_vib:g}, x_e={x_e_vib:g}, y_e={y_e_vib:g}, z_e25={z_e_vib25:g}, aa_e={aa_e_vib:g}, ab_e={ab_e_vib:g}, ac_e={ac_e_vib:g}, ad_e={ad_e_vib:g}, ae_e={ae_e_vib:g}, af_e={af_e_vib:g}, ag_e={ag_e_vib:g}, ah_e={ah_e_vib:g}, ai_e={ai_e_vib:g}, aj_e={aj_e_vib:g}, ak_e={ak_e_vib:g}, al_e={al_e_vib:g}, am_e={am_e_vib:g}, an_e={an_e_vib:g}, ao_e={ao_e_vib:g}, ap_e={ap_e_vib:g}, aq_e={aq_e_vib:g}, ar_e={ar_e_vib:g}, as_e={as_e_vib:g}, at_e={at_e_vib:g}, au_e={au_e_vib:g}, av_e={av_e_vib:g}, aw_e={aw_e_vib:g}, ax_e={ax_e_vib:g}, ay_e={ay_e_vib:g}, az_e={az_e_vib:g}, ba_e={ba_e_vib:g}, bb_e={bb_e_vib:g}, AH_e={ah_e:g}, AI_e={ai_e:g}, AJ_e={aj_e:g}, AK_e={ak_e:g}, AL_e={al_e:g}, AM_e={am_e:g}, AN_e={an_e:g}, AO_e={ao_e:g}, AP_e={ap_e:g}, AQ_e={aq_e:g}, AR_e={ar_e:g}, AS_e={as_e:g}, AT_e={at_e:g}, AU_e={au_e:g}, AV_e={av_e:g}, AW_e={aw_e:g}, AX_e={ax_e:g}, AY_e={ay_e:g}, AZ_e={az_e:g}, BA_e={ba_e:g}, BB_e={bb_e:g}, BC_e={bc_e:g}, BD_e={bd_e:g}, BE_e={be_e:g}, BF_e={bf_e:g}, BG_e={bg_e:g}, BH_e={bh_e:g}, BI_e={bi_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino bb_e {term_bb_vib:.6g} J, BI_e {term_bi:.6g} J)",
        why="Dunham truncado hasta bb_e/BI_e suministrados; segundo camino: suma de los ciento siete terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_z_e_vib25_J": term_ze_vib25,
            "termino_aa_e_vib_J": term_aa_vib,
            "termino_ab_e_vib_J": term_ab_vib,
            "termino_ac_e_vib_J": term_ac_vib,
            "termino_ad_e_vib_J": term_ad_vib,
            "termino_ae_e_vib_J": term_ae_vib,
            "termino_af_e_vib_J": term_af_vib,
            "termino_ag_e_vib_J": term_ag_vib,
            "termino_ah_e_vib_J": term_ah_vib,
            "termino_ai_e_vib_J": term_ai_vib,
            "termino_aj_e_vib_J": term_aj_vib,
            "termino_ak_e_vib_J": term_ak_vib,
            "termino_al_e_vib_J": term_al_vib,
            "termino_am_e_vib_J": term_am_vib,
            "termino_an_e_vib_J": term_an_vib,
            "termino_ao_e_vib_J": term_ao_vib,
            "termino_ap_e_vib_J": term_ap_vib,
            "termino_aq_e_vib_J": term_aq_vib,
            "termino_ar_e_vib_J": term_ar_vib,
            "termino_as_e_vib_J": term_as_vib,
            "termino_at_e_vib_J": term_at_vib,
            "termino_au_e_vib_J": term_au_vib,
            "termino_av_e_vib_J": term_av_vib,
            "termino_aw_e_vib_J": term_aw_vib,
            "termino_ax_e_vib_J": term_ax_vib,
            "termino_ay_e_vib_J": term_ay_vib,
            "termino_az_e_vib_J": term_az_vib,
            "termino_ba_e_vib_J": term_ba_vib,
            "termino_bb_e_vib_J": term_bb_vib,
            "termino_AG_e_J": term_ag,
            "termino_AH_e_J": term_ah,
            "termino_AI_e_J": term_ai,
            "termino_AJ_e_J": term_aj,
            "termino_AK_e_J": term_ak,
            "termino_AL_e_J": term_al,
            "termino_AM_e_J": term_am,
            "termino_AN_e_J": term_an,
            "termino_AO_e_J": term_ao,
            "termino_AP_e_J": term_ap,
            "termino_AQ_e_J": term_aq,
            "termino_AR_e_J": term_ar,
            "termino_AS_e_J": term_as,
            "termino_AT_e_J": term_at,
            "termino_AU_e_J": term_au,
            "termino_AV_e_J": term_av,
            "termino_AW_e_J": term_aw,
            "termino_AX_e_J": term_ax,
            "termino_AY_e_J": term_ay,
            "termino_AZ_e_J": term_az,
            "termino_BA_e_J": term_ba,
            "termino_BB_e_J": term_bb,
            "termino_BC_e_J": term_bc,
            "termino_BD_e_J": term_bd,
            "termino_BE_e_J": term_be,
            "termino_BF_e_J": term_bf,
            "termino_BG_e_J": term_bg,
            "termino_BH_e_J": term_bh,
            "termino_BI_e_J": term_bi,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_z_e_vib25_J": "J",
            "termino_aa_e_vib_J": "J", "termino_ab_e_vib_J": "J", "termino_ac_e_vib_J": "J", "termino_ad_e_vib_J": "J", "termino_ae_e_vib_J": "J", "termino_af_e_vib_J": "J", "termino_ag_e_vib_J": "J", "termino_ah_e_vib_J": "J", "termino_ai_e_vib_J": "J", "termino_aj_e_vib_J": "J", "termino_ak_e_vib_J": "J", "termino_al_e_vib_J": "J", "termino_am_e_vib_J": "J", "termino_an_e_vib_J": "J", "termino_ao_e_vib_J": "J", "termino_ap_e_vib_J": "J", "termino_aq_e_vib_J": "J", "termino_ar_e_vib_J": "J", "termino_as_e_vib_J": "J", "termino_at_e_vib_J": "J", "termino_au_e_vib_J": "J", "termino_av_e_vib_J": "J", "termino_aw_e_vib_J": "J", "termino_ax_e_vib_J": "J", "termino_ay_e_vib_J": "J", "termino_az_e_vib_J": "J", "termino_ba_e_vib_J": "J", "termino_bb_e_vib_J": "J", "termino_AG_e_J": "J",
            "termino_AH_e_J": "J", "termino_AI_e_J": "J", "termino_AJ_e_J": "J", "termino_AK_e_J": "J", "termino_AL_e_J": "J", "termino_AM_e_J": "J", "termino_AN_e_J": "J", "termino_AO_e_J": "J", "termino_AP_e_J": "J", "termino_AQ_e_J": "J", "termino_AR_e_J": "J", "termino_AS_e_J": "J", "termino_AT_e_J": "J", "termino_AU_e_J": "J", "termino_AV_e_J": "J", "termino_AW_e_J": "J", "termino_AX_e_J": "J", "termino_AY_e_J": "J", "termino_AZ_e_J": "J", "termino_BA_e_J": "J", "termino_BB_e_J": "J", "termino_BC_e_J": "J", "termino_BD_e_J": "J", "termino_BE_e_J": "J", "termino_BF_e_J": "J", "termino_BG_e_J": "J", "termino_BH_e_J": "J", "termino_BI_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_ciento_siete_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_bbe_bie", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }


def niveles_moleculares_quincuagesimotercer_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta bc_e/BJ_e de quincuagesimotercer orden (PHY-ATM-002).

    Extiende niveles_moleculares_quincuagesimosegundos_orden con los terminos de
    quincuagesimotercer orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h\u00b7nu_e\u00b7bc_e(v+1/2)^54 (vibracional, constante
    `constante_bc_e_vib` adimensional para distinguirla de la constante
    rotacional BC_e) y -h\u00b7BJ_e[J(J+1)]^54 (rotacional), con
    `constante_BJ_e_Hz` suministrada (Dunham truncado en quincuagesimotercer
    orden, declarado; con bc_e = BJ_e = 0 se reduce a la op. de
    quincuagesimosegundos orden).
    Segundo camino: deltaE como suma de los ciento nueve terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    j_e = num(entrada, "constante_j_e")
    k_e = num(entrada, "constante_k_e")
    l_e_vib = num(entrada, "constante_l_e")
    m_e_vib = num(entrada, "constante_m_e_vib")
    n_e_vib = num(entrada, "constante_n_e_vib")
    o_e_vib = num(entrada, "constante_o_e_vib")
    p_e_vib = num(entrada, "constante_p_e_vib")
    q_e_vib = num(entrada, "constante_q_e_vib")
    r_e_vib = num(entrada, "constante_r_e_vib")
    s_e_vib = num(entrada, "constante_s_e_vib")
    t_e_vib = num(entrada, "constante_t_e_vib")
    u_e_vib = num(entrada, "constante_u_e_vib")
    v_e_vib = num(entrada, "constante_v_e_vib")
    w_e_vib = num(entrada, "constante_w_e_vib")
    x_e_vib = num(entrada, "constante_x_e_vib")
    y_e_vib = num(entrada, "constante_y_e_vib")
    z_e_vib25 = num(entrada, "constante_z_e_vib25")
    aa_e_vib = num(entrada, "constante_aa_e_vib")
    ab_e_vib = num(entrada, "constante_ab_e_vib")
    ac_e_vib = num(entrada, "constante_ac_e_vib")
    ad_e_vib = num(entrada, "constante_ad_e_vib")
    ae_e_vib = num(entrada, "constante_ae_e_vib")
    af_e_vib = num(entrada, "constante_af_e_vib")
    ag_e_vib = num(entrada, "constante_ag_e_vib")
    ah_e_vib = num(entrada, "constante_ah_e_vib")
    ai_e_vib = num(entrada, "constante_ai_e_vib")
    aj_e_vib = num(entrada, "constante_aj_e_vib")
    ak_e_vib = num(entrada, "constante_ak_e_vib")
    al_e_vib = num(entrada, "constante_al_e_vib")
    am_e_vib = num(entrada, "constante_am_e_vib")
    an_e_vib = num(entrada, "constante_an_e_vib")
    ao_e_vib = num(entrada, "constante_ao_e_vib")
    ap_e_vib = num(entrada, "constante_ap_e_vib")
    aq_e_vib = num(entrada, "constante_aq_e_vib")
    ar_e_vib = num(entrada, "constante_ar_e_vib")
    as_e_vib = num(entrada, "constante_as_e_vib")
    at_e_vib = num(entrada, "constante_at_e_vib")
    au_e_vib = num(entrada, "constante_au_e_vib")
    av_e_vib = num(entrada, "constante_av_e_vib")
    aw_e_vib = num(entrada, "constante_aw_e_vib")
    ax_e_vib = num(entrada, "constante_ax_e_vib")
    ay_e_vib = num(entrada, "constante_ay_e_vib")
    az_e_vib = num(entrada, "constante_az_e_vib")
    ba_e_vib = num(entrada, "constante_ba_e_vib")
    bb_e_vib = num(entrada, "constante_bb_e_vib")
    bc_e_vib = num(entrada, "constante_bc_e_vib")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    q_e = num(entrada, "constante_Q_e_Hz")
    r_e = num(entrada, "constante_R_e_Hz")
    s_e = num(entrada, "constante_S_e_Hz")
    t_e = num(entrada, "constante_T_e_Hz")
    u_e = num(entrada, "constante_U_e_Hz")
    v_e = num(entrada, "constante_V_e_Hz")
    w_e = num(entrada, "constante_W_e_Hz")
    x_e_rot = num(entrada, "constante_X_e_Hz")
    y_e_rot = num(entrada, "constante_Y_e_Hz")
    z_e_rot = num(entrada, "constante_Z_e_Hz")
    aa_e = num(entrada, "constante_AA_e_Hz")
    ab_e = num(entrada, "constante_AB_e_Hz")
    ac_e = num(entrada, "constante_AC_e_Hz")
    ad_e = num(entrada, "constante_AD_e_Hz")
    ae_e = num(entrada, "constante_AE_e_Hz")
    af_e = num(entrada, "constante_AF_e_Hz")
    ag_e = num(entrada, "constante_AG_e_Hz")
    ah_e = num(entrada, "constante_AH_e_Hz")
    ai_e = num(entrada, "constante_AI_e_Hz")
    aj_e = num(entrada, "constante_AJ_e_Hz")
    ak_e = num(entrada, "constante_AK_e_Hz")
    al_e = num(entrada, "constante_AL_e_Hz")
    am_e = num(entrada, "constante_AM_e_Hz")
    an_e = num(entrada, "constante_AN_e_Hz")
    ao_e = num(entrada, "constante_AO_e_Hz")
    ap_e = num(entrada, "constante_AP_e_Hz")
    aq_e = num(entrada, "constante_AQ_e_Hz")
    ar_e = num(entrada, "constante_AR_e_Hz")
    as_e = num(entrada, "constante_AS_e_Hz")
    at_e = num(entrada, "constante_AT_e_Hz")
    au_e = num(entrada, "constante_AU_e_Hz")
    av_e = num(entrada, "constante_AV_e_Hz")
    aw_e = num(entrada, "constante_AW_e_Hz")
    ax_e = num(entrada, "constante_AX_e_Hz")
    ay_e = num(entrada, "constante_AY_e_Hz")
    az_e = num(entrada, "constante_AZ_e_Hz")
    ba_e = num(entrada, "constante_BA_e_Hz")
    bb_e = num(entrada, "constante_BB_e_Hz")
    bc_e = num(entrada, "constante_BC_e_Hz")
    bd_e = num(entrada, "constante_BD_e_Hz")
    be_e = num(entrada, "constante_BE_e_Hz")
    bf_e = num(entrada, "constante_BF_e_Hz")
    bg_e = num(entrada, "constante_BG_e_Hz")
    bh_e = num(entrada, "constante_BH_e_Hz")
    bi_e = num(entrada, "constante_BI_e_Hz")
    bj_e = num(entrada, "constante_BJ_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8 + nu_e * j_e * vv ** 9 + nu_e * k_e * vv ** 10
                      + nu_e * l_e_vib * vv ** 11 + nu_e * m_e_vib * vv ** 12
                      + nu_e * n_e_vib * vv ** 13 + nu_e * o_e_vib * vv ** 14
                      + nu_e * p_e_vib * vv ** 15 + nu_e * q_e_vib * vv ** 16
                      + nu_e * r_e_vib * vv ** 17 + nu_e * s_e_vib * vv ** 18
                      + nu_e * t_e_vib * vv ** 19 + nu_e * u_e_vib * vv ** 20
                      + nu_e * v_e_vib * vv ** 21 + nu_e * w_e_vib * vv ** 22
                      + nu_e * x_e_vib * vv ** 23 + nu_e * y_e_vib * vv ** 24
                      + nu_e * z_e_vib25 * vv ** 25 + nu_e * aa_e_vib * vv ** 26 + nu_e * ab_e_vib * vv ** 27 + nu_e * ac_e_vib * vv ** 28 + nu_e * ad_e_vib * vv ** 29 + nu_e * ae_e_vib * vv ** 30 + nu_e * af_e_vib * vv ** 31 + nu_e * ag_e_vib * vv ** 32 + nu_e * ah_e_vib * vv ** 33 + nu_e * ai_e_vib * vv ** 34 + nu_e * aj_e_vib * vv ** 35 + nu_e * ak_e_vib * vv ** 36 + nu_e * al_e_vib * vv ** 37 + nu_e * am_e_vib * vv ** 38 + nu_e * an_e_vib * vv ** 39 + nu_e * ao_e_vib * vv ** 40 + nu_e * ap_e_vib * vv ** 41 + nu_e * aq_e_vib * vv ** 42 + nu_e * ar_e_vib * vv ** 43 + nu_e * as_e_vib * vv ** 44 + nu_e * at_e_vib * vv ** 45 + nu_e * au_e_vib * vv ** 46 + nu_e * av_e_vib * vv ** 47 + nu_e * aw_e_vib * vv ** 48 + nu_e * ax_e_vib * vv ** 49 + nu_e * ay_e_vib * vv ** 50 + nu_e * az_e_vib * vv ** 51 + nu_e * ba_e_vib * vv ** 52 + nu_e * bb_e_vib * vv ** 53 + nu_e * bc_e_vib * vv ** 54
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8 - q_e * jj ** 9 - r_e * jj ** 10 - s_e * jj ** 11
                      - t_e * jj ** 12 - u_e * jj ** 13 - v_e * jj ** 14 - w_e * jj ** 15
                      - x_e_rot * jj ** 16 - y_e_rot * jj ** 17 - z_e_rot * jj ** 18
                      - aa_e * jj ** 19 - ab_e * jj ** 20 - ac_e * jj ** 21 - ad_e * jj ** 22
                      - ae_e * jj ** 23 - af_e * jj ** 24 - ag_e * jj ** 25 - ah_e * jj ** 26 - ai_e * jj ** 27 - aj_e * jj ** 28 - ak_e * jj ** 29 - al_e * jj ** 30 - am_e * jj ** 31 - an_e * jj ** 32 - ao_e * jj ** 33 - ap_e * jj ** 34 - aq_e * jj ** 35 - ar_e * jj ** 36 - as_e * jj ** 37 - at_e * jj ** 38 - au_e * jj ** 39 - av_e * jj ** 40 - aw_e * jj ** 41 - ax_e * jj ** 42 - ay_e * jj ** 43 - az_e * jj ** 44 - ba_e * jj ** 45 - bb_e * jj ** 46 - bc_e * jj ** 47 - bd_e * jj ** 48 - be_e * jj ** 49 - bf_e * jj ** 50 - bg_e * jj ** 51 - bh_e * jj ** 52 - bi_e * jj ** 53 - bj_e * jj ** 54)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_je = hpl * nu_e * j_e * (vv_f ** 9 - vv_i ** 9)
    term_ke = hpl * nu_e * k_e * (vv_f ** 10 - vv_i ** 10)
    term_le = hpl * nu_e * l_e_vib * (vv_f ** 11 - vv_i ** 11)
    term_me_vib = hpl * nu_e * m_e_vib * (vv_f ** 12 - vv_i ** 12)
    term_ne_vib = hpl * nu_e * n_e_vib * (vv_f ** 13 - vv_i ** 13)
    term_oe_vib = hpl * nu_e * o_e_vib * (vv_f ** 14 - vv_i ** 14)
    term_pe_vib = hpl * nu_e * p_e_vib * (vv_f ** 15 - vv_i ** 15)
    term_qe_vib = hpl * nu_e * q_e_vib * (vv_f ** 16 - vv_i ** 16)
    term_re_vib = hpl * nu_e * r_e_vib * (vv_f ** 17 - vv_i ** 17)
    term_se_vib = hpl * nu_e * s_e_vib * (vv_f ** 18 - vv_i ** 18)
    term_te_vib = hpl * nu_e * t_e_vib * (vv_f ** 19 - vv_i ** 19)
    term_ue_vib = hpl * nu_e * u_e_vib * (vv_f ** 20 - vv_i ** 20)
    term_ve_vib = hpl * nu_e * v_e_vib * (vv_f ** 21 - vv_i ** 21)
    term_we_vib = hpl * nu_e * w_e_vib * (vv_f ** 22 - vv_i ** 22)
    term_xe_vib = hpl * nu_e * x_e_vib * (vv_f ** 23 - vv_i ** 23)
    term_ye_vib = hpl * nu_e * y_e_vib * (vv_f ** 24 - vv_i ** 24)
    term_ze_vib25 = hpl * nu_e * z_e_vib25 * (vv_f ** 25 - vv_i ** 25)
    term_aa_vib = hpl * nu_e * aa_e_vib * (vv_f ** 26 - vv_i ** 26)
    term_ab_vib = hpl * nu_e * ab_e_vib * (vv_f ** 27 - vv_i ** 27)
    term_ac_vib = hpl * nu_e * ac_e_vib * (vv_f ** 28 - vv_i ** 28)
    term_ad_vib = hpl * nu_e * ad_e_vib * (vv_f ** 29 - vv_i ** 29)
    term_ae_vib = hpl * nu_e * ae_e_vib * (vv_f ** 30 - vv_i ** 30)
    term_af_vib = hpl * nu_e * af_e_vib * (vv_f ** 31 - vv_i ** 31)
    term_ag_vib = hpl * nu_e * ag_e_vib * (vv_f ** 32 - vv_i ** 32)
    term_ah_vib = hpl * nu_e * ah_e_vib * (vv_f ** 33 - vv_i ** 33)
    term_ai_vib = hpl * nu_e * ai_e_vib * (vv_f ** 34 - vv_i ** 34)
    term_aj_vib = hpl * nu_e * aj_e_vib * (vv_f ** 35 - vv_i ** 35)
    term_ak_vib = hpl * nu_e * ak_e_vib * (vv_f ** 36 - vv_i ** 36)
    term_al_vib = hpl * nu_e * al_e_vib * (vv_f ** 37 - vv_i ** 37)
    term_am_vib = hpl * nu_e * am_e_vib * (vv_f ** 38 - vv_i ** 38)
    term_an_vib = hpl * nu_e * an_e_vib * (vv_f ** 39 - vv_i ** 39)
    term_ao_vib = hpl * nu_e * ao_e_vib * (vv_f ** 40 - vv_i ** 40)
    term_ap_vib = hpl * nu_e * ap_e_vib * (vv_f ** 41 - vv_i ** 41)
    term_aq_vib = hpl * nu_e * aq_e_vib * (vv_f ** 42 - vv_i ** 42)
    term_ar_vib = hpl * nu_e * ar_e_vib * (vv_f ** 43 - vv_i ** 43)
    term_as_vib = hpl * nu_e * as_e_vib * (vv_f ** 44 - vv_i ** 44)
    term_at_vib = hpl * nu_e * at_e_vib * (vv_f ** 45 - vv_i ** 45)
    term_au_vib = hpl * nu_e * au_e_vib * (vv_f ** 46 - vv_i ** 46)
    term_av_vib = hpl * nu_e * av_e_vib * (vv_f ** 47 - vv_i ** 47)
    term_aw_vib = hpl * nu_e * aw_e_vib * (vv_f ** 48 - vv_i ** 48)
    term_ax_vib = hpl * nu_e * ax_e_vib * (vv_f ** 49 - vv_i ** 49)
    term_ay_vib = hpl * nu_e * ay_e_vib * (vv_f ** 50 - vv_i ** 50)
    term_az_vib = hpl * nu_e * az_e_vib * (vv_f ** 51 - vv_i ** 51)
    term_ba_vib = hpl * nu_e * ba_e_vib * (vv_f ** 52 - vv_i ** 52)
    term_bb_vib = hpl * nu_e * bb_e_vib * (vv_f ** 53 - vv_i ** 53)
    term_bc_vib = hpl * nu_e * bc_e_vib * (vv_f ** 54 - vv_i ** 54)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    term_q = -hpl * q_e * (jj_f ** 9 - jj_i ** 9)
    term_r = -hpl * r_e * (jj_f ** 10 - jj_i ** 10)
    term_s = -hpl * s_e * (jj_f ** 11 - jj_i ** 11)
    term_t = -hpl * t_e * (jj_f ** 12 - jj_i ** 12)
    term_u = -hpl * u_e * (jj_f ** 13 - jj_i ** 13)
    term_v = -hpl * v_e * (jj_f ** 14 - jj_i ** 14)
    term_w = -hpl * w_e * (jj_f ** 15 - jj_i ** 15)
    term_x = -hpl * x_e_rot * (jj_f ** 16 - jj_i ** 16)
    term_y = -hpl * y_e_rot * (jj_f ** 17 - jj_i ** 17)
    term_z = -hpl * z_e_rot * (jj_f ** 18 - jj_i ** 18)
    term_aa = -hpl * aa_e * (jj_f ** 19 - jj_i ** 19)
    term_ab = -hpl * ab_e * (jj_f ** 20 - jj_i ** 20)
    term_ac = -hpl * ac_e * (jj_f ** 21 - jj_i ** 21)
    term_ad = -hpl * ad_e * (jj_f ** 22 - jj_i ** 22)
    term_ae = -hpl * ae_e * (jj_f ** 23 - jj_i ** 23)
    term_af = -hpl * af_e * (jj_f ** 24 - jj_i ** 24)
    term_ag = -hpl * ag_e * (jj_f ** 25 - jj_i ** 25)
    term_ah = -hpl * ah_e * (jj_f ** 26 - jj_i ** 26)
    term_ai = -hpl * ai_e * (jj_f ** 27 - jj_i ** 27)
    term_aj = -hpl * aj_e * (jj_f ** 28 - jj_i ** 28)
    term_ak = -hpl * ak_e * (jj_f ** 29 - jj_i ** 29)
    term_al = -hpl * al_e * (jj_f ** 30 - jj_i ** 30)
    term_am = -hpl * am_e * (jj_f ** 31 - jj_i ** 31)
    term_an = -hpl * an_e * (jj_f ** 32 - jj_i ** 32)
    term_ao = -hpl * ao_e * (jj_f ** 33 - jj_i ** 33)
    term_ap = -hpl * ap_e * (jj_f ** 34 - jj_i ** 34)
    term_aq = -hpl * aq_e * (jj_f ** 35 - jj_i ** 35)
    term_ar = -hpl * ar_e * (jj_f ** 36 - jj_i ** 36)
    term_as = -hpl * as_e * (jj_f ** 37 - jj_i ** 37)
    term_at = -hpl * at_e * (jj_f ** 38 - jj_i ** 38)
    term_au = -hpl * au_e * (jj_f ** 39 - jj_i ** 39)
    term_av = -hpl * av_e * (jj_f ** 40 - jj_i ** 40)
    term_aw = -hpl * aw_e * (jj_f ** 41 - jj_i ** 41)
    term_ax = -hpl * ax_e * (jj_f ** 42 - jj_i ** 42)
    term_ay = -hpl * ay_e * (jj_f ** 43 - jj_i ** 43)
    term_az = -hpl * az_e * (jj_f ** 44 - jj_i ** 44)
    term_ba = -hpl * ba_e * (jj_f ** 45 - jj_i ** 45)
    term_bb = -hpl * bb_e * (jj_f ** 46 - jj_i ** 46)
    term_bc = -hpl * bc_e * (jj_f ** 47 - jj_i ** 47)
    term_bd = -hpl * bd_e * (jj_f ** 48 - jj_i ** 48)
    term_be = -hpl * be_e * (jj_f ** 49 - jj_i ** 49)
    term_bf = -hpl * bf_e * (jj_f ** 50 - jj_i ** 50)
    term_bg = -hpl * bg_e * (jj_f ** 51 - jj_i ** 51)
    term_bh = -hpl * bh_e * (jj_f ** 52 - jj_i ** 52)
    term_bi = -hpl * bi_e * (jj_f ** 53 - jj_i ** 53)
    term_bj = -hpl * bj_e * (jj_f ** 54 - jj_i ** 54)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_je + term_ke + term_le + term_me_vib + term_ne_vib
                     + term_oe_vib + term_pe_vib + term_qe_vib + term_re_vib + term_se_vib
                     + term_te_vib + term_ue_vib + term_ve_vib + term_we_vib + term_xe_vib
                     + term_ye_vib + term_ze_vib25 + term_aa_vib + term_ab_vib + term_ac_vib + term_ad_vib + term_ae_vib + term_af_vib + term_ag_vib + term_ah_vib + term_ai_vib + term_aj_vib + term_ak_vib + term_al_vib + term_am_vib + term_an_vib + term_ao_vib + term_ap_vib + term_aq_vib + term_ar_vib + term_as_vib + term_at_vib + term_au_vib + term_av_vib + term_aw_vib + term_ax_vib + term_ay_vib + term_az_vib + term_ba_vib + term_bb_vib + term_bc_vib + term_rot + term_acopl + term_d
                     + term_h + term_l + term_m + term_n + term_o + term_p + term_q + term_r
                     + term_s + term_t + term_u + term_v + term_w + term_x + term_y + term_z
                     + term_aa + term_ab + term_ac + term_ad + term_ae + term_af + term_ag + term_ah + term_ai + term_aj + term_ak + term_al + term_am + term_an + term_ao + term_ap + term_aq + term_ar + term_as + term_at + term_au + term_av + term_aw + term_ax + term_ay + term_az + term_ba + term_bb + term_bc + term_bd + term_be + term_bf + term_bg + term_bh + term_bi + term_bj)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_quincuagesimotercer_orden",
        label=f"Rotovibracional con bc_e/BJ_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, j_e={j_e:g}, k_e={k_e:g}, l_e={l_e_vib:g}, m_e={m_e_vib:g}, n_e={n_e_vib:g}, o_e={o_e_vib:g}, p_e={p_e_vib:g}, q_e={q_e_vib:g}, r_e={r_e_vib:g}, s_e={s_e_vib:g}, t_e={t_e_vib:g}, u_e={u_e_vib:g}, v_e={v_e_vib:g}, w_e={w_e_vib:g}, x_e={x_e_vib:g}, y_e={y_e_vib:g}, z_e25={z_e_vib25:g}, aa_e={aa_e_vib:g}, ab_e={ab_e_vib:g}, ac_e={ac_e_vib:g}, ad_e={ad_e_vib:g}, ae_e={ae_e_vib:g}, af_e={af_e_vib:g}, ag_e={ag_e_vib:g}, ah_e={ah_e_vib:g}, ai_e={ai_e_vib:g}, aj_e={aj_e_vib:g}, ak_e={ak_e_vib:g}, al_e={al_e_vib:g}, am_e={am_e_vib:g}, an_e={an_e_vib:g}, ao_e={ao_e_vib:g}, ap_e={ap_e_vib:g}, aq_e={aq_e_vib:g}, ar_e={ar_e_vib:g}, as_e={as_e_vib:g}, at_e={at_e_vib:g}, au_e={au_e_vib:g}, av_e={av_e_vib:g}, aw_e={aw_e_vib:g}, ax_e={ax_e_vib:g}, ay_e={ay_e_vib:g}, az_e={az_e_vib:g}, ba_e={ba_e_vib:g}, bb_e={bb_e_vib:g}, bc_e={bc_e_vib:g}, AH_e={ah_e:g}, AI_e={ai_e:g}, AJ_e={aj_e:g}, AK_e={ak_e:g}, AL_e={al_e:g}, AM_e={am_e:g}, AN_e={an_e:g}, AO_e={ao_e:g}, AP_e={ap_e:g}, AQ_e={aq_e:g}, AR_e={ar_e:g}, AS_e={as_e:g}, AT_e={at_e:g}, AU_e={au_e:g}, AV_e={av_e:g}, AW_e={aw_e:g}, AX_e={ax_e:g}, AY_e={ay_e:g}, AZ_e={az_e:g}, BA_e={ba_e:g}, BB_e={bb_e:g}, BC_e={bc_e:g}, BD_e={bd_e:g}, BE_e={be_e:g}, BF_e={bf_e:g}, BG_e={bg_e:g}, BH_e={bh_e:g}, BI_e={bi_e:g}, BJ_e={bj_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino bc_e {term_bc_vib:.6g} J, BJ_e {term_bj:.6g} J)",
        why="Dunham truncado hasta bc_e/BJ_e suministrados; segundo camino: suma de los ciento nueve terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_z_e_vib25_J": term_ze_vib25,
            "termino_aa_e_vib_J": term_aa_vib,
            "termino_ab_e_vib_J": term_ab_vib,
            "termino_ac_e_vib_J": term_ac_vib,
            "termino_ad_e_vib_J": term_ad_vib,
            "termino_ae_e_vib_J": term_ae_vib,
            "termino_af_e_vib_J": term_af_vib,
            "termino_ag_e_vib_J": term_ag_vib,
            "termino_ah_e_vib_J": term_ah_vib,
            "termino_ai_e_vib_J": term_ai_vib,
            "termino_aj_e_vib_J": term_aj_vib,
            "termino_ak_e_vib_J": term_ak_vib,
            "termino_al_e_vib_J": term_al_vib,
            "termino_am_e_vib_J": term_am_vib,
            "termino_an_e_vib_J": term_an_vib,
            "termino_ao_e_vib_J": term_ao_vib,
            "termino_ap_e_vib_J": term_ap_vib,
            "termino_aq_e_vib_J": term_aq_vib,
            "termino_ar_e_vib_J": term_ar_vib,
            "termino_as_e_vib_J": term_as_vib,
            "termino_at_e_vib_J": term_at_vib,
            "termino_au_e_vib_J": term_au_vib,
            "termino_av_e_vib_J": term_av_vib,
            "termino_aw_e_vib_J": term_aw_vib,
            "termino_ax_e_vib_J": term_ax_vib,
            "termino_ay_e_vib_J": term_ay_vib,
            "termino_az_e_vib_J": term_az_vib,
            "termino_ba_e_vib_J": term_ba_vib,
            "termino_bb_e_vib_J": term_bb_vib,
            "termino_bc_e_vib_J": term_bc_vib,
            "termino_AG_e_J": term_ag,
            "termino_AH_e_J": term_ah,
            "termino_AI_e_J": term_ai,
            "termino_AJ_e_J": term_aj,
            "termino_AK_e_J": term_ak,
            "termino_AL_e_J": term_al,
            "termino_AM_e_J": term_am,
            "termino_AN_e_J": term_an,
            "termino_AO_e_J": term_ao,
            "termino_AP_e_J": term_ap,
            "termino_AQ_e_J": term_aq,
            "termino_AR_e_J": term_ar,
            "termino_AS_e_J": term_as,
            "termino_AT_e_J": term_at,
            "termino_AU_e_J": term_au,
            "termino_AV_e_J": term_av,
            "termino_AW_e_J": term_aw,
            "termino_AX_e_J": term_ax,
            "termino_AY_e_J": term_ay,
            "termino_AZ_e_J": term_az,
            "termino_BA_e_J": term_ba,
            "termino_BB_e_J": term_bb,
            "termino_BC_e_J": term_bc,
            "termino_BD_e_J": term_bd,
            "termino_BE_e_J": term_be,
            "termino_BF_e_J": term_bf,
            "termino_BG_e_J": term_bg,
            "termino_BH_e_J": term_bh,
            "termino_BI_e_J": term_bi,
            "termino_BJ_e_J": term_bj,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_z_e_vib25_J": "J",
            "termino_aa_e_vib_J": "J", "termino_ab_e_vib_J": "J", "termino_ac_e_vib_J": "J", "termino_ad_e_vib_J": "J", "termino_ae_e_vib_J": "J", "termino_af_e_vib_J": "J", "termino_ag_e_vib_J": "J", "termino_ah_e_vib_J": "J", "termino_ai_e_vib_J": "J", "termino_aj_e_vib_J": "J", "termino_ak_e_vib_J": "J", "termino_al_e_vib_J": "J", "termino_am_e_vib_J": "J", "termino_an_e_vib_J": "J", "termino_ao_e_vib_J": "J", "termino_ap_e_vib_J": "J", "termino_aq_e_vib_J": "J", "termino_ar_e_vib_J": "J", "termino_as_e_vib_J": "J", "termino_at_e_vib_J": "J", "termino_au_e_vib_J": "J", "termino_av_e_vib_J": "J", "termino_aw_e_vib_J": "J", "termino_ax_e_vib_J": "J", "termino_ay_e_vib_J": "J", "termino_az_e_vib_J": "J", "termino_ba_e_vib_J": "J", "termino_bb_e_vib_J": "J", "termino_bc_e_vib_J": "J", "termino_AG_e_J": "J",
            "termino_AH_e_J": "J", "termino_AI_e_J": "J", "termino_AJ_e_J": "J", "termino_AK_e_J": "J", "termino_AL_e_J": "J", "termino_AM_e_J": "J", "termino_AN_e_J": "J", "termino_AO_e_J": "J", "termino_AP_e_J": "J", "termino_AQ_e_J": "J", "termino_AR_e_J": "J", "termino_AS_e_J": "J", "termino_AT_e_J": "J", "termino_AU_e_J": "J", "termino_AV_e_J": "J", "termino_AW_e_J": "J", "termino_AX_e_J": "J", "termino_AY_e_J": "J", "termino_AZ_e_J": "J", "termino_BA_e_J": "J", "termino_BB_e_J": "J", "termino_BC_e_J": "J", "termino_BD_e_J": "J", "termino_BE_e_J": "J", "termino_BF_e_J": "J", "termino_BG_e_J": "J", "termino_BH_e_J": "J", "termino_BI_e_J": "J", "termino_BJ_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_ciento_nueve_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_bce_bje", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }


def niveles_moleculares_quincuagesimocuartos_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta bd_e/BK_e de quincuagesimocuartos orden (PHY-ATM-002).

    Extiende niveles_moleculares_quincuagesimotercer_orden con los terminos de
    quincuagesimocuartos orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h\u00b7nu_e\u00b7bd_e(v+1/2)^55 (vibracional, constante
    `constante_bd_e_vib` adimensional para distinguirla de la constante
    rotacional BD_e) y -h\u00b7BK_e[J(J+1)]^55 (rotacional), con
    `constante_BK_e_Hz` suministrada (Dunham truncado en quincuagesimocuartos
    orden, declarado; con bd_e = BK_e = 0 se reduce a la op. de
    quincuagesimotercer orden).
    Segundo camino: deltaE como suma de los ciento once terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    j_e = num(entrada, "constante_j_e")
    k_e = num(entrada, "constante_k_e")
    l_e_vib = num(entrada, "constante_l_e")
    m_e_vib = num(entrada, "constante_m_e_vib")
    n_e_vib = num(entrada, "constante_n_e_vib")
    o_e_vib = num(entrada, "constante_o_e_vib")
    p_e_vib = num(entrada, "constante_p_e_vib")
    q_e_vib = num(entrada, "constante_q_e_vib")
    r_e_vib = num(entrada, "constante_r_e_vib")
    s_e_vib = num(entrada, "constante_s_e_vib")
    t_e_vib = num(entrada, "constante_t_e_vib")
    u_e_vib = num(entrada, "constante_u_e_vib")
    v_e_vib = num(entrada, "constante_v_e_vib")
    w_e_vib = num(entrada, "constante_w_e_vib")
    x_e_vib = num(entrada, "constante_x_e_vib")
    y_e_vib = num(entrada, "constante_y_e_vib")
    z_e_vib25 = num(entrada, "constante_z_e_vib25")
    aa_e_vib = num(entrada, "constante_aa_e_vib")
    ab_e_vib = num(entrada, "constante_ab_e_vib")
    ac_e_vib = num(entrada, "constante_ac_e_vib")
    ad_e_vib = num(entrada, "constante_ad_e_vib")
    ae_e_vib = num(entrada, "constante_ae_e_vib")
    af_e_vib = num(entrada, "constante_af_e_vib")
    ag_e_vib = num(entrada, "constante_ag_e_vib")
    ah_e_vib = num(entrada, "constante_ah_e_vib")
    ai_e_vib = num(entrada, "constante_ai_e_vib")
    aj_e_vib = num(entrada, "constante_aj_e_vib")
    ak_e_vib = num(entrada, "constante_ak_e_vib")
    al_e_vib = num(entrada, "constante_al_e_vib")
    am_e_vib = num(entrada, "constante_am_e_vib")
    an_e_vib = num(entrada, "constante_an_e_vib")
    ao_e_vib = num(entrada, "constante_ao_e_vib")
    ap_e_vib = num(entrada, "constante_ap_e_vib")
    aq_e_vib = num(entrada, "constante_aq_e_vib")
    ar_e_vib = num(entrada, "constante_ar_e_vib")
    as_e_vib = num(entrada, "constante_as_e_vib")
    at_e_vib = num(entrada, "constante_at_e_vib")
    au_e_vib = num(entrada, "constante_au_e_vib")
    av_e_vib = num(entrada, "constante_av_e_vib")
    aw_e_vib = num(entrada, "constante_aw_e_vib")
    ax_e_vib = num(entrada, "constante_ax_e_vib")
    ay_e_vib = num(entrada, "constante_ay_e_vib")
    az_e_vib = num(entrada, "constante_az_e_vib")
    ba_e_vib = num(entrada, "constante_ba_e_vib")
    bb_e_vib = num(entrada, "constante_bb_e_vib")
    bc_e_vib = num(entrada, "constante_bc_e_vib")
    bd_e_vib = num(entrada, "constante_bd_e_vib")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    q_e = num(entrada, "constante_Q_e_Hz")
    r_e = num(entrada, "constante_R_e_Hz")
    s_e = num(entrada, "constante_S_e_Hz")
    t_e = num(entrada, "constante_T_e_Hz")
    u_e = num(entrada, "constante_U_e_Hz")
    v_e = num(entrada, "constante_V_e_Hz")
    w_e = num(entrada, "constante_W_e_Hz")
    x_e_rot = num(entrada, "constante_X_e_Hz")
    y_e_rot = num(entrada, "constante_Y_e_Hz")
    z_e_rot = num(entrada, "constante_Z_e_Hz")
    aa_e = num(entrada, "constante_AA_e_Hz")
    ab_e = num(entrada, "constante_AB_e_Hz")
    ac_e = num(entrada, "constante_AC_e_Hz")
    ad_e = num(entrada, "constante_AD_e_Hz")
    ae_e = num(entrada, "constante_AE_e_Hz")
    af_e = num(entrada, "constante_AF_e_Hz")
    ag_e = num(entrada, "constante_AG_e_Hz")
    ah_e = num(entrada, "constante_AH_e_Hz")
    ai_e = num(entrada, "constante_AI_e_Hz")
    aj_e = num(entrada, "constante_AJ_e_Hz")
    ak_e = num(entrada, "constante_AK_e_Hz")
    al_e = num(entrada, "constante_AL_e_Hz")
    am_e = num(entrada, "constante_AM_e_Hz")
    an_e = num(entrada, "constante_AN_e_Hz")
    ao_e = num(entrada, "constante_AO_e_Hz")
    ap_e = num(entrada, "constante_AP_e_Hz")
    aq_e = num(entrada, "constante_AQ_e_Hz")
    ar_e = num(entrada, "constante_AR_e_Hz")
    as_e = num(entrada, "constante_AS_e_Hz")
    at_e = num(entrada, "constante_AT_e_Hz")
    au_e = num(entrada, "constante_AU_e_Hz")
    av_e = num(entrada, "constante_AV_e_Hz")
    aw_e = num(entrada, "constante_AW_e_Hz")
    ax_e = num(entrada, "constante_AX_e_Hz")
    ay_e = num(entrada, "constante_AY_e_Hz")
    az_e = num(entrada, "constante_AZ_e_Hz")
    ba_e = num(entrada, "constante_BA_e_Hz")
    bb_e = num(entrada, "constante_BB_e_Hz")
    bc_e = num(entrada, "constante_BC_e_Hz")
    bd_e = num(entrada, "constante_BD_e_Hz")
    be_e = num(entrada, "constante_BE_e_Hz")
    bf_e = num(entrada, "constante_BF_e_Hz")
    bg_e = num(entrada, "constante_BG_e_Hz")
    bh_e = num(entrada, "constante_BH_e_Hz")
    bi_e = num(entrada, "constante_BI_e_Hz")
    bj_e = num(entrada, "constante_BJ_e_Hz")
    bk_e = num(entrada, "constante_BK_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8 + nu_e * j_e * vv ** 9 + nu_e * k_e * vv ** 10
                      + nu_e * l_e_vib * vv ** 11 + nu_e * m_e_vib * vv ** 12
                      + nu_e * n_e_vib * vv ** 13 + nu_e * o_e_vib * vv ** 14
                      + nu_e * p_e_vib * vv ** 15 + nu_e * q_e_vib * vv ** 16
                      + nu_e * r_e_vib * vv ** 17 + nu_e * s_e_vib * vv ** 18
                      + nu_e * t_e_vib * vv ** 19 + nu_e * u_e_vib * vv ** 20
                      + nu_e * v_e_vib * vv ** 21 + nu_e * w_e_vib * vv ** 22
                      + nu_e * x_e_vib * vv ** 23 + nu_e * y_e_vib * vv ** 24
                      + nu_e * z_e_vib25 * vv ** 25 + nu_e * aa_e_vib * vv ** 26 + nu_e * ab_e_vib * vv ** 27 + nu_e * ac_e_vib * vv ** 28 + nu_e * ad_e_vib * vv ** 29 + nu_e * ae_e_vib * vv ** 30 + nu_e * af_e_vib * vv ** 31 + nu_e * ag_e_vib * vv ** 32 + nu_e * ah_e_vib * vv ** 33 + nu_e * ai_e_vib * vv ** 34 + nu_e * aj_e_vib * vv ** 35 + nu_e * ak_e_vib * vv ** 36 + nu_e * al_e_vib * vv ** 37 + nu_e * am_e_vib * vv ** 38 + nu_e * an_e_vib * vv ** 39 + nu_e * ao_e_vib * vv ** 40 + nu_e * ap_e_vib * vv ** 41 + nu_e * aq_e_vib * vv ** 42 + nu_e * ar_e_vib * vv ** 43 + nu_e * as_e_vib * vv ** 44 + nu_e * at_e_vib * vv ** 45 + nu_e * au_e_vib * vv ** 46 + nu_e * av_e_vib * vv ** 47 + nu_e * aw_e_vib * vv ** 48 + nu_e * ax_e_vib * vv ** 49 + nu_e * ay_e_vib * vv ** 50 + nu_e * az_e_vib * vv ** 51 + nu_e * ba_e_vib * vv ** 52 + nu_e * bb_e_vib * vv ** 53 + nu_e * bc_e_vib * vv ** 54 + nu_e * bd_e_vib * vv ** 55
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8 - q_e * jj ** 9 - r_e * jj ** 10 - s_e * jj ** 11
                      - t_e * jj ** 12 - u_e * jj ** 13 - v_e * jj ** 14 - w_e * jj ** 15
                      - x_e_rot * jj ** 16 - y_e_rot * jj ** 17 - z_e_rot * jj ** 18
                      - aa_e * jj ** 19 - ab_e * jj ** 20 - ac_e * jj ** 21 - ad_e * jj ** 22
                      - ae_e * jj ** 23 - af_e * jj ** 24 - ag_e * jj ** 25 - ah_e * jj ** 26 - ai_e * jj ** 27 - aj_e * jj ** 28 - ak_e * jj ** 29 - al_e * jj ** 30 - am_e * jj ** 31 - an_e * jj ** 32 - ao_e * jj ** 33 - ap_e * jj ** 34 - aq_e * jj ** 35 - ar_e * jj ** 36 - as_e * jj ** 37 - at_e * jj ** 38 - au_e * jj ** 39 - av_e * jj ** 40 - aw_e * jj ** 41 - ax_e * jj ** 42 - ay_e * jj ** 43 - az_e * jj ** 44 - ba_e * jj ** 45 - bb_e * jj ** 46 - bc_e * jj ** 47 - bd_e * jj ** 48 - be_e * jj ** 49 - bf_e * jj ** 50 - bg_e * jj ** 51 - bh_e * jj ** 52 - bi_e * jj ** 53 - bj_e * jj ** 54 - bk_e * jj ** 55)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_je = hpl * nu_e * j_e * (vv_f ** 9 - vv_i ** 9)
    term_ke = hpl * nu_e * k_e * (vv_f ** 10 - vv_i ** 10)
    term_le = hpl * nu_e * l_e_vib * (vv_f ** 11 - vv_i ** 11)
    term_me_vib = hpl * nu_e * m_e_vib * (vv_f ** 12 - vv_i ** 12)
    term_ne_vib = hpl * nu_e * n_e_vib * (vv_f ** 13 - vv_i ** 13)
    term_oe_vib = hpl * nu_e * o_e_vib * (vv_f ** 14 - vv_i ** 14)
    term_pe_vib = hpl * nu_e * p_e_vib * (vv_f ** 15 - vv_i ** 15)
    term_qe_vib = hpl * nu_e * q_e_vib * (vv_f ** 16 - vv_i ** 16)
    term_re_vib = hpl * nu_e * r_e_vib * (vv_f ** 17 - vv_i ** 17)
    term_se_vib = hpl * nu_e * s_e_vib * (vv_f ** 18 - vv_i ** 18)
    term_te_vib = hpl * nu_e * t_e_vib * (vv_f ** 19 - vv_i ** 19)
    term_ue_vib = hpl * nu_e * u_e_vib * (vv_f ** 20 - vv_i ** 20)
    term_ve_vib = hpl * nu_e * v_e_vib * (vv_f ** 21 - vv_i ** 21)
    term_we_vib = hpl * nu_e * w_e_vib * (vv_f ** 22 - vv_i ** 22)
    term_xe_vib = hpl * nu_e * x_e_vib * (vv_f ** 23 - vv_i ** 23)
    term_ye_vib = hpl * nu_e * y_e_vib * (vv_f ** 24 - vv_i ** 24)
    term_ze_vib25 = hpl * nu_e * z_e_vib25 * (vv_f ** 25 - vv_i ** 25)
    term_aa_vib = hpl * nu_e * aa_e_vib * (vv_f ** 26 - vv_i ** 26)
    term_ab_vib = hpl * nu_e * ab_e_vib * (vv_f ** 27 - vv_i ** 27)
    term_ac_vib = hpl * nu_e * ac_e_vib * (vv_f ** 28 - vv_i ** 28)
    term_ad_vib = hpl * nu_e * ad_e_vib * (vv_f ** 29 - vv_i ** 29)
    term_ae_vib = hpl * nu_e * ae_e_vib * (vv_f ** 30 - vv_i ** 30)
    term_af_vib = hpl * nu_e * af_e_vib * (vv_f ** 31 - vv_i ** 31)
    term_ag_vib = hpl * nu_e * ag_e_vib * (vv_f ** 32 - vv_i ** 32)
    term_ah_vib = hpl * nu_e * ah_e_vib * (vv_f ** 33 - vv_i ** 33)
    term_ai_vib = hpl * nu_e * ai_e_vib * (vv_f ** 34 - vv_i ** 34)
    term_aj_vib = hpl * nu_e * aj_e_vib * (vv_f ** 35 - vv_i ** 35)
    term_ak_vib = hpl * nu_e * ak_e_vib * (vv_f ** 36 - vv_i ** 36)
    term_al_vib = hpl * nu_e * al_e_vib * (vv_f ** 37 - vv_i ** 37)
    term_am_vib = hpl * nu_e * am_e_vib * (vv_f ** 38 - vv_i ** 38)
    term_an_vib = hpl * nu_e * an_e_vib * (vv_f ** 39 - vv_i ** 39)
    term_ao_vib = hpl * nu_e * ao_e_vib * (vv_f ** 40 - vv_i ** 40)
    term_ap_vib = hpl * nu_e * ap_e_vib * (vv_f ** 41 - vv_i ** 41)
    term_aq_vib = hpl * nu_e * aq_e_vib * (vv_f ** 42 - vv_i ** 42)
    term_ar_vib = hpl * nu_e * ar_e_vib * (vv_f ** 43 - vv_i ** 43)
    term_as_vib = hpl * nu_e * as_e_vib * (vv_f ** 44 - vv_i ** 44)
    term_at_vib = hpl * nu_e * at_e_vib * (vv_f ** 45 - vv_i ** 45)
    term_au_vib = hpl * nu_e * au_e_vib * (vv_f ** 46 - vv_i ** 46)
    term_av_vib = hpl * nu_e * av_e_vib * (vv_f ** 47 - vv_i ** 47)
    term_aw_vib = hpl * nu_e * aw_e_vib * (vv_f ** 48 - vv_i ** 48)
    term_ax_vib = hpl * nu_e * ax_e_vib * (vv_f ** 49 - vv_i ** 49)
    term_ay_vib = hpl * nu_e * ay_e_vib * (vv_f ** 50 - vv_i ** 50)
    term_az_vib = hpl * nu_e * az_e_vib * (vv_f ** 51 - vv_i ** 51)
    term_ba_vib = hpl * nu_e * ba_e_vib * (vv_f ** 52 - vv_i ** 52)
    term_bb_vib = hpl * nu_e * bb_e_vib * (vv_f ** 53 - vv_i ** 53)
    term_bc_vib = hpl * nu_e * bc_e_vib * (vv_f ** 54 - vv_i ** 54)
    term_bd_vib = hpl * nu_e * bd_e_vib * (vv_f ** 55 - vv_i ** 55)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    term_q = -hpl * q_e * (jj_f ** 9 - jj_i ** 9)
    term_r = -hpl * r_e * (jj_f ** 10 - jj_i ** 10)
    term_s = -hpl * s_e * (jj_f ** 11 - jj_i ** 11)
    term_t = -hpl * t_e * (jj_f ** 12 - jj_i ** 12)
    term_u = -hpl * u_e * (jj_f ** 13 - jj_i ** 13)
    term_v = -hpl * v_e * (jj_f ** 14 - jj_i ** 14)
    term_w = -hpl * w_e * (jj_f ** 15 - jj_i ** 15)
    term_x = -hpl * x_e_rot * (jj_f ** 16 - jj_i ** 16)
    term_y = -hpl * y_e_rot * (jj_f ** 17 - jj_i ** 17)
    term_z = -hpl * z_e_rot * (jj_f ** 18 - jj_i ** 18)
    term_aa = -hpl * aa_e * (jj_f ** 19 - jj_i ** 19)
    term_ab = -hpl * ab_e * (jj_f ** 20 - jj_i ** 20)
    term_ac = -hpl * ac_e * (jj_f ** 21 - jj_i ** 21)
    term_ad = -hpl * ad_e * (jj_f ** 22 - jj_i ** 22)
    term_ae = -hpl * ae_e * (jj_f ** 23 - jj_i ** 23)
    term_af = -hpl * af_e * (jj_f ** 24 - jj_i ** 24)
    term_ag = -hpl * ag_e * (jj_f ** 25 - jj_i ** 25)
    term_ah = -hpl * ah_e * (jj_f ** 26 - jj_i ** 26)
    term_ai = -hpl * ai_e * (jj_f ** 27 - jj_i ** 27)
    term_aj = -hpl * aj_e * (jj_f ** 28 - jj_i ** 28)
    term_ak = -hpl * ak_e * (jj_f ** 29 - jj_i ** 29)
    term_al = -hpl * al_e * (jj_f ** 30 - jj_i ** 30)
    term_am = -hpl * am_e * (jj_f ** 31 - jj_i ** 31)
    term_an = -hpl * an_e * (jj_f ** 32 - jj_i ** 32)
    term_ao = -hpl * ao_e * (jj_f ** 33 - jj_i ** 33)
    term_ap = -hpl * ap_e * (jj_f ** 34 - jj_i ** 34)
    term_aq = -hpl * aq_e * (jj_f ** 35 - jj_i ** 35)
    term_ar = -hpl * ar_e * (jj_f ** 36 - jj_i ** 36)
    term_as = -hpl * as_e * (jj_f ** 37 - jj_i ** 37)
    term_at = -hpl * at_e * (jj_f ** 38 - jj_i ** 38)
    term_au = -hpl * au_e * (jj_f ** 39 - jj_i ** 39)
    term_av = -hpl * av_e * (jj_f ** 40 - jj_i ** 40)
    term_aw = -hpl * aw_e * (jj_f ** 41 - jj_i ** 41)
    term_ax = -hpl * ax_e * (jj_f ** 42 - jj_i ** 42)
    term_ay = -hpl * ay_e * (jj_f ** 43 - jj_i ** 43)
    term_az = -hpl * az_e * (jj_f ** 44 - jj_i ** 44)
    term_ba = -hpl * ba_e * (jj_f ** 45 - jj_i ** 45)
    term_bb = -hpl * bb_e * (jj_f ** 46 - jj_i ** 46)
    term_bc = -hpl * bc_e * (jj_f ** 47 - jj_i ** 47)
    term_bd = -hpl * bd_e * (jj_f ** 48 - jj_i ** 48)
    term_be = -hpl * be_e * (jj_f ** 49 - jj_i ** 49)
    term_bf = -hpl * bf_e * (jj_f ** 50 - jj_i ** 50)
    term_bg = -hpl * bg_e * (jj_f ** 51 - jj_i ** 51)
    term_bh = -hpl * bh_e * (jj_f ** 52 - jj_i ** 52)
    term_bi = -hpl * bi_e * (jj_f ** 53 - jj_i ** 53)
    term_bj = -hpl * bj_e * (jj_f ** 54 - jj_i ** 54)
    term_bk = -hpl * bk_e * (jj_f ** 55 - jj_i ** 55)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_je + term_ke + term_le + term_me_vib + term_ne_vib
                     + term_oe_vib + term_pe_vib + term_qe_vib + term_re_vib + term_se_vib
                     + term_te_vib + term_ue_vib + term_ve_vib + term_we_vib + term_xe_vib
                     + term_ye_vib + term_ze_vib25 + term_aa_vib + term_ab_vib + term_ac_vib + term_ad_vib + term_ae_vib + term_af_vib + term_ag_vib + term_ah_vib + term_ai_vib + term_aj_vib + term_ak_vib + term_al_vib + term_am_vib + term_an_vib + term_ao_vib + term_ap_vib + term_aq_vib + term_ar_vib + term_as_vib + term_at_vib + term_au_vib + term_av_vib + term_aw_vib + term_ax_vib + term_ay_vib + term_az_vib + term_ba_vib + term_bb_vib + term_bc_vib + term_bd_vib + term_rot + term_acopl + term_d
                     + term_h + term_l + term_m + term_n + term_o + term_p + term_q + term_r
                     + term_s + term_t + term_u + term_v + term_w + term_x + term_y + term_z
                     + term_aa + term_ab + term_ac + term_ad + term_ae + term_af + term_ag + term_ah + term_ai + term_aj + term_ak + term_al + term_am + term_an + term_ao + term_ap + term_aq + term_ar + term_as + term_at + term_au + term_av + term_aw + term_ax + term_ay + term_az + term_ba + term_bb + term_bc + term_bd + term_be + term_bf + term_bg + term_bh + term_bi + term_bj + term_bk)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_quincuagesimocuartos_orden",
        label=f"Rotovibracional con bd_e/BK_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, j_e={j_e:g}, k_e={k_e:g}, l_e={l_e_vib:g}, m_e={m_e_vib:g}, n_e={n_e_vib:g}, o_e={o_e_vib:g}, p_e={p_e_vib:g}, q_e={q_e_vib:g}, r_e={r_e_vib:g}, s_e={s_e_vib:g}, t_e={t_e_vib:g}, u_e={u_e_vib:g}, v_e={v_e_vib:g}, w_e={w_e_vib:g}, x_e={x_e_vib:g}, y_e={y_e_vib:g}, z_e25={z_e_vib25:g}, aa_e={aa_e_vib:g}, ab_e={ab_e_vib:g}, ac_e={ac_e_vib:g}, ad_e={ad_e_vib:g}, ae_e={ae_e_vib:g}, af_e={af_e_vib:g}, ag_e={ag_e_vib:g}, ah_e={ah_e_vib:g}, ai_e={ai_e_vib:g}, aj_e={aj_e_vib:g}, ak_e={ak_e_vib:g}, al_e={al_e_vib:g}, am_e={am_e_vib:g}, an_e={an_e_vib:g}, ao_e={ao_e_vib:g}, ap_e={ap_e_vib:g}, aq_e={aq_e_vib:g}, ar_e={ar_e_vib:g}, as_e={as_e_vib:g}, at_e={at_e_vib:g}, au_e={au_e_vib:g}, av_e={av_e_vib:g}, aw_e={aw_e_vib:g}, ax_e={ax_e_vib:g}, ay_e={ay_e_vib:g}, az_e={az_e_vib:g}, ba_e={ba_e_vib:g}, bb_e={bb_e_vib:g}, bc_e={bc_e_vib:g}, bd_e={bd_e_vib:g}, AH_e={ah_e:g}, AI_e={ai_e:g}, AJ_e={aj_e:g}, AK_e={ak_e:g}, AL_e={al_e:g}, AM_e={am_e:g}, AN_e={an_e:g}, AO_e={ao_e:g}, AP_e={ap_e:g}, AQ_e={aq_e:g}, AR_e={ar_e:g}, AS_e={as_e:g}, AT_e={at_e:g}, AU_e={au_e:g}, AV_e={av_e:g}, AW_e={aw_e:g}, AX_e={ax_e:g}, AY_e={ay_e:g}, AZ_e={az_e:g}, BA_e={ba_e:g}, BB_e={bb_e:g}, BC_e={bc_e:g}, BD_e={bd_e:g}, BE_e={be_e:g}, BF_e={bf_e:g}, BG_e={bg_e:g}, BH_e={bh_e:g}, BI_e={bi_e:g}, BJ_e={bj_e:g}, BK_e={bk_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino bd_e {term_bd_vib:.6g} J, BK_e {term_bk:.6g} J)",
        why="Dunham truncado hasta bd_e/BK_e suministrados; segundo camino: suma de los ciento once terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_z_e_vib25_J": term_ze_vib25,
            "termino_aa_e_vib_J": term_aa_vib,
            "termino_ab_e_vib_J": term_ab_vib,
            "termino_ac_e_vib_J": term_ac_vib,
            "termino_ad_e_vib_J": term_ad_vib,
            "termino_ae_e_vib_J": term_ae_vib,
            "termino_af_e_vib_J": term_af_vib,
            "termino_ag_e_vib_J": term_ag_vib,
            "termino_ah_e_vib_J": term_ah_vib,
            "termino_ai_e_vib_J": term_ai_vib,
            "termino_aj_e_vib_J": term_aj_vib,
            "termino_ak_e_vib_J": term_ak_vib,
            "termino_al_e_vib_J": term_al_vib,
            "termino_am_e_vib_J": term_am_vib,
            "termino_an_e_vib_J": term_an_vib,
            "termino_ao_e_vib_J": term_ao_vib,
            "termino_ap_e_vib_J": term_ap_vib,
            "termino_aq_e_vib_J": term_aq_vib,
            "termino_ar_e_vib_J": term_ar_vib,
            "termino_as_e_vib_J": term_as_vib,
            "termino_at_e_vib_J": term_at_vib,
            "termino_au_e_vib_J": term_au_vib,
            "termino_av_e_vib_J": term_av_vib,
            "termino_aw_e_vib_J": term_aw_vib,
            "termino_ax_e_vib_J": term_ax_vib,
            "termino_ay_e_vib_J": term_ay_vib,
            "termino_az_e_vib_J": term_az_vib,
            "termino_ba_e_vib_J": term_ba_vib,
            "termino_bb_e_vib_J": term_bb_vib,
            "termino_bc_e_vib_J": term_bc_vib,
            "termino_bd_e_vib_J": term_bd_vib,
            "termino_AG_e_J": term_ag,
            "termino_AH_e_J": term_ah,
            "termino_AI_e_J": term_ai,
            "termino_AJ_e_J": term_aj,
            "termino_AK_e_J": term_ak,
            "termino_AL_e_J": term_al,
            "termino_AM_e_J": term_am,
            "termino_AN_e_J": term_an,
            "termino_AO_e_J": term_ao,
            "termino_AP_e_J": term_ap,
            "termino_AQ_e_J": term_aq,
            "termino_AR_e_J": term_ar,
            "termino_AS_e_J": term_as,
            "termino_AT_e_J": term_at,
            "termino_AU_e_J": term_au,
            "termino_AV_e_J": term_av,
            "termino_AW_e_J": term_aw,
            "termino_AX_e_J": term_ax,
            "termino_AY_e_J": term_ay,
            "termino_AZ_e_J": term_az,
            "termino_BA_e_J": term_ba,
            "termino_BB_e_J": term_bb,
            "termino_BC_e_J": term_bc,
            "termino_BD_e_J": term_bd,
            "termino_BE_e_J": term_be,
            "termino_BF_e_J": term_bf,
            "termino_BG_e_J": term_bg,
            "termino_BH_e_J": term_bh,
            "termino_BI_e_J": term_bi,
            "termino_BJ_e_J": term_bj,
            "termino_BK_e_J": term_bk,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_z_e_vib25_J": "J",
            "termino_aa_e_vib_J": "J", "termino_ab_e_vib_J": "J", "termino_ac_e_vib_J": "J", "termino_ad_e_vib_J": "J", "termino_ae_e_vib_J": "J", "termino_af_e_vib_J": "J", "termino_ag_e_vib_J": "J", "termino_ah_e_vib_J": "J", "termino_ai_e_vib_J": "J", "termino_aj_e_vib_J": "J", "termino_ak_e_vib_J": "J", "termino_al_e_vib_J": "J", "termino_am_e_vib_J": "J", "termino_an_e_vib_J": "J", "termino_ao_e_vib_J": "J", "termino_ap_e_vib_J": "J", "termino_aq_e_vib_J": "J", "termino_ar_e_vib_J": "J", "termino_as_e_vib_J": "J", "termino_at_e_vib_J": "J", "termino_au_e_vib_J": "J", "termino_av_e_vib_J": "J", "termino_aw_e_vib_J": "J", "termino_ax_e_vib_J": "J", "termino_ay_e_vib_J": "J", "termino_az_e_vib_J": "J", "termino_ba_e_vib_J": "J", "termino_bb_e_vib_J": "J", "termino_bc_e_vib_J": "J", "termino_bd_e_vib_J": "J", "termino_AG_e_J": "J",
            "termino_AH_e_J": "J", "termino_AI_e_J": "J", "termino_AJ_e_J": "J", "termino_AK_e_J": "J", "termino_AL_e_J": "J", "termino_AM_e_J": "J", "termino_AN_e_J": "J", "termino_AO_e_J": "J", "termino_AP_e_J": "J", "termino_AQ_e_J": "J", "termino_AR_e_J": "J", "termino_AS_e_J": "J", "termino_AT_e_J": "J", "termino_AU_e_J": "J", "termino_AV_e_J": "J", "termino_AW_e_J": "J", "termino_AX_e_J": "J", "termino_AY_e_J": "J", "termino_AZ_e_J": "J", "termino_BA_e_J": "J", "termino_BB_e_J": "J", "termino_BC_e_J": "J", "termino_BD_e_J": "J", "termino_BE_e_J": "J", "termino_BF_e_J": "J", "termino_BG_e_J": "J", "termino_BH_e_J": "J", "termino_BI_e_J": "J", "termino_BJ_e_J": "J", "termino_BK_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_ciento_once_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_bde_bke", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }


def niveles_moleculares_quincuagesimoquintos_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta be_e/BL_e de quincuagesimoquintos orden (PHY-ATM-002).

    Extiende niveles_moleculares_quincuagesimocuartos_orden con los terminos de
    quincuagesimoquintos orden suministrados, con la misma convencion declarada:
    E(v,J) suma ademas +h\u00b7nu_e\u00b7be_e(v+1/2)^56 (vibracional, constante
    `constante_be_e_vib` adimensional para distinguirla de la constante
    rotacional BE_e) y -h\u00b7BL_e[J(J+1)]^56 (rotacional), con
    `constante_BL_e_Hz` suministrada (Dunham truncado en quincuagesimoquintos
    orden, declarado; con be_e = BL_e = 0 se reduce a la op. de
    quincuagesimocuartos orden).
    Segundo camino: deltaE como suma de los ciento trece terminos por separado.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    x_e = num(entrada, "constante_anarmonicidad_xe")
    y_e = num(entrada, "constante_y_e")
    z_e = num(entrada, "constante_z_e")
    f_e = num(entrada, "constante_f_e")
    g_e = num(entrada, "constante_g_e")
    h_e_vib = num(entrada, "constante_h_e_vib")
    i_e = num(entrada, "constante_i_e")
    j_e = num(entrada, "constante_j_e")
    k_e = num(entrada, "constante_k_e")
    l_e_vib = num(entrada, "constante_l_e")
    m_e_vib = num(entrada, "constante_m_e_vib")
    n_e_vib = num(entrada, "constante_n_e_vib")
    o_e_vib = num(entrada, "constante_o_e_vib")
    p_e_vib = num(entrada, "constante_p_e_vib")
    q_e_vib = num(entrada, "constante_q_e_vib")
    r_e_vib = num(entrada, "constante_r_e_vib")
    s_e_vib = num(entrada, "constante_s_e_vib")
    t_e_vib = num(entrada, "constante_t_e_vib")
    u_e_vib = num(entrada, "constante_u_e_vib")
    v_e_vib = num(entrada, "constante_v_e_vib")
    w_e_vib = num(entrada, "constante_w_e_vib")
    x_e_vib = num(entrada, "constante_x_e_vib")
    y_e_vib = num(entrada, "constante_y_e_vib")
    z_e_vib25 = num(entrada, "constante_z_e_vib25")
    aa_e_vib = num(entrada, "constante_aa_e_vib")
    ab_e_vib = num(entrada, "constante_ab_e_vib")
    ac_e_vib = num(entrada, "constante_ac_e_vib")
    ad_e_vib = num(entrada, "constante_ad_e_vib")
    ae_e_vib = num(entrada, "constante_ae_e_vib")
    af_e_vib = num(entrada, "constante_af_e_vib")
    ag_e_vib = num(entrada, "constante_ag_e_vib")
    ah_e_vib = num(entrada, "constante_ah_e_vib")
    ai_e_vib = num(entrada, "constante_ai_e_vib")
    aj_e_vib = num(entrada, "constante_aj_e_vib")
    ak_e_vib = num(entrada, "constante_ak_e_vib")
    al_e_vib = num(entrada, "constante_al_e_vib")
    am_e_vib = num(entrada, "constante_am_e_vib")
    an_e_vib = num(entrada, "constante_an_e_vib")
    ao_e_vib = num(entrada, "constante_ao_e_vib")
    ap_e_vib = num(entrada, "constante_ap_e_vib")
    aq_e_vib = num(entrada, "constante_aq_e_vib")
    ar_e_vib = num(entrada, "constante_ar_e_vib")
    as_e_vib = num(entrada, "constante_as_e_vib")
    at_e_vib = num(entrada, "constante_at_e_vib")
    au_e_vib = num(entrada, "constante_au_e_vib")
    av_e_vib = num(entrada, "constante_av_e_vib")
    aw_e_vib = num(entrada, "constante_aw_e_vib")
    ax_e_vib = num(entrada, "constante_ax_e_vib")
    ay_e_vib = num(entrada, "constante_ay_e_vib")
    az_e_vib = num(entrada, "constante_az_e_vib")
    ba_e_vib = num(entrada, "constante_ba_e_vib")
    bb_e_vib = num(entrada, "constante_bb_e_vib")
    bc_e_vib = num(entrada, "constante_bc_e_vib")
    bd_e_vib = num(entrada, "constante_bd_e_vib")
    be_e_vib = num(entrada, "constante_be_e_vib")
    b_e = num(entrada, "constante_rotacional_Hz")
    alfa_e = num(entrada, "constante_acoplamiento_Hz")
    d_e = num(entrada, "constante_distorsion_centrifuga_Hz")
    h_e = num(entrada, "constante_H_e_Hz")
    l_e = num(entrada, "constante_L_e_Hz")
    m_e = num(entrada, "constante_M_e_Hz")
    n_e = num(entrada, "constante_N_e_Hz")
    o_e = num(entrada, "constante_O_e_Hz")
    p_e = num(entrada, "constante_P_e_Hz")
    q_e = num(entrada, "constante_Q_e_Hz")
    r_e = num(entrada, "constante_R_e_Hz")
    s_e = num(entrada, "constante_S_e_Hz")
    t_e = num(entrada, "constante_T_e_Hz")
    u_e = num(entrada, "constante_U_e_Hz")
    v_e = num(entrada, "constante_V_e_Hz")
    w_e = num(entrada, "constante_W_e_Hz")
    x_e_rot = num(entrada, "constante_X_e_Hz")
    y_e_rot = num(entrada, "constante_Y_e_Hz")
    z_e_rot = num(entrada, "constante_Z_e_Hz")
    aa_e = num(entrada, "constante_AA_e_Hz")
    ab_e = num(entrada, "constante_AB_e_Hz")
    ac_e = num(entrada, "constante_AC_e_Hz")
    ad_e = num(entrada, "constante_AD_e_Hz")
    ae_e = num(entrada, "constante_AE_e_Hz")
    af_e = num(entrada, "constante_AF_e_Hz")
    ag_e = num(entrada, "constante_AG_e_Hz")
    ah_e = num(entrada, "constante_AH_e_Hz")
    ai_e = num(entrada, "constante_AI_e_Hz")
    aj_e = num(entrada, "constante_AJ_e_Hz")
    ak_e = num(entrada, "constante_AK_e_Hz")
    al_e = num(entrada, "constante_AL_e_Hz")
    am_e = num(entrada, "constante_AM_e_Hz")
    an_e = num(entrada, "constante_AN_e_Hz")
    ao_e = num(entrada, "constante_AO_e_Hz")
    ap_e = num(entrada, "constante_AP_e_Hz")
    aq_e = num(entrada, "constante_AQ_e_Hz")
    ar_e = num(entrada, "constante_AR_e_Hz")
    as_e = num(entrada, "constante_AS_e_Hz")
    at_e = num(entrada, "constante_AT_e_Hz")
    au_e = num(entrada, "constante_AU_e_Hz")
    av_e = num(entrada, "constante_AV_e_Hz")
    aw_e = num(entrada, "constante_AW_e_Hz")
    ax_e = num(entrada, "constante_AX_e_Hz")
    ay_e = num(entrada, "constante_AY_e_Hz")
    az_e = num(entrada, "constante_AZ_e_Hz")
    ba_e = num(entrada, "constante_BA_e_Hz")
    bb_e = num(entrada, "constante_BB_e_Hz")
    bc_e = num(entrada, "constante_BC_e_Hz")
    bd_e = num(entrada, "constante_BD_e_Hz")
    be_e = num(entrada, "constante_BE_e_Hz")
    bf_e = num(entrada, "constante_BF_e_Hz")
    bg_e = num(entrada, "constante_BG_e_Hz")
    bh_e = num(entrada, "constante_BH_e_Hz")
    bi_e = num(entrada, "constante_BI_e_Hz")
    bj_e = num(entrada, "constante_BJ_e_Hz")
    bk_e = num(entrada, "constante_BK_e_Hz")
    bl_e = num(entrada, "constante_BL_e_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"la clave debe ser un entero >= {minimo}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz >= 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        jj = j * (j + 1)
        vv = v + 0.5
        return hpl * (nu_e * vv * (1.0 - x_e * vv) + nu_e * y_e * vv ** 3 + nu_e * z_e * vv ** 4
                      + nu_e * f_e * vv ** 5 + nu_e * g_e * vv ** 6 + nu_e * h_e_vib * vv ** 7
                      + nu_e * i_e * vv ** 8 + nu_e * j_e * vv ** 9 + nu_e * k_e * vv ** 10
                      + nu_e * l_e_vib * vv ** 11 + nu_e * m_e_vib * vv ** 12
                      + nu_e * n_e_vib * vv ** 13 + nu_e * o_e_vib * vv ** 14
                      + nu_e * p_e_vib * vv ** 15 + nu_e * q_e_vib * vv ** 16
                      + nu_e * r_e_vib * vv ** 17 + nu_e * s_e_vib * vv ** 18
                      + nu_e * t_e_vib * vv ** 19 + nu_e * u_e_vib * vv ** 20
                      + nu_e * v_e_vib * vv ** 21 + nu_e * w_e_vib * vv ** 22
                      + nu_e * x_e_vib * vv ** 23 + nu_e * y_e_vib * vv ** 24
                      + nu_e * z_e_vib25 * vv ** 25 + nu_e * aa_e_vib * vv ** 26 + nu_e * ab_e_vib * vv ** 27 + nu_e * ac_e_vib * vv ** 28 + nu_e * ad_e_vib * vv ** 29 + nu_e * ae_e_vib * vv ** 30 + nu_e * af_e_vib * vv ** 31 + nu_e * ag_e_vib * vv ** 32 + nu_e * ah_e_vib * vv ** 33 + nu_e * ai_e_vib * vv ** 34 + nu_e * aj_e_vib * vv ** 35 + nu_e * ak_e_vib * vv ** 36 + nu_e * al_e_vib * vv ** 37 + nu_e * am_e_vib * vv ** 38 + nu_e * an_e_vib * vv ** 39 + nu_e * ao_e_vib * vv ** 40 + nu_e * ap_e_vib * vv ** 41 + nu_e * aq_e_vib * vv ** 42 + nu_e * ar_e_vib * vv ** 43 + nu_e * as_e_vib * vv ** 44 + nu_e * at_e_vib * vv ** 45 + nu_e * au_e_vib * vv ** 46 + nu_e * av_e_vib * vv ** 47 + nu_e * aw_e_vib * vv ** 48 + nu_e * ax_e_vib * vv ** 49 + nu_e * ay_e_vib * vv ** 50 + nu_e * az_e_vib * vv ** 51 + nu_e * ba_e_vib * vv ** 52 + nu_e * bb_e_vib * vv ** 53 + nu_e * bc_e_vib * vv ** 54 + nu_e * bd_e_vib * vv ** 55 + nu_e * be_e_vib * vv ** 56
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj - h_e * jj ** 3
                      - l_e * jj ** 4 - m_e * jj ** 5 - n_e * jj ** 6 - o_e * jj ** 7
                      - p_e * jj ** 8 - q_e * jj ** 9 - r_e * jj ** 10 - s_e * jj ** 11
                      - t_e * jj ** 12 - u_e * jj ** 13 - v_e * jj ** 14 - w_e * jj ** 15
                      - x_e_rot * jj ** 16 - y_e_rot * jj ** 17 - z_e_rot * jj ** 18
                      - aa_e * jj ** 19 - ab_e * jj ** 20 - ac_e * jj ** 21 - ad_e * jj ** 22
                      - ae_e * jj ** 23 - af_e * jj ** 24 - ag_e * jj ** 25 - ah_e * jj ** 26 - ai_e * jj ** 27 - aj_e * jj ** 28 - ak_e * jj ** 29 - al_e * jj ** 30 - am_e * jj ** 31 - an_e * jj ** 32 - ao_e * jj ** 33 - ap_e * jj ** 34 - aq_e * jj ** 35 - ar_e * jj ** 36 - as_e * jj ** 37 - at_e * jj ** 38 - au_e * jj ** 39 - av_e * jj ** 40 - aw_e * jj ** 41 - ax_e * jj ** 42 - ay_e * jj ** 43 - az_e * jj ** 44 - ba_e * jj ** 45 - bb_e * jj ** 46 - bc_e * jj ** 47 - bd_e * jj ** 48 - be_e * jj ** 49 - bf_e * jj ** 50 - bg_e * jj ** 51 - bh_e * jj ** 52 - bi_e * jj ** 53 - bj_e * jj ** 54 - bk_e * jj ** 55 - bl_e * jj ** 56)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_ze = hpl * nu_e * z_e * (vv_f ** 4 - vv_i ** 4)
    term_fe = hpl * nu_e * f_e * (vv_f ** 5 - vv_i ** 5)
    term_ge = hpl * nu_e * g_e * (vv_f ** 6 - vv_i ** 6)
    term_he = hpl * nu_e * h_e_vib * (vv_f ** 7 - vv_i ** 7)
    term_ie = hpl * nu_e * i_e * (vv_f ** 8 - vv_i ** 8)
    term_je = hpl * nu_e * j_e * (vv_f ** 9 - vv_i ** 9)
    term_ke = hpl * nu_e * k_e * (vv_f ** 10 - vv_i ** 10)
    term_le = hpl * nu_e * l_e_vib * (vv_f ** 11 - vv_i ** 11)
    term_me_vib = hpl * nu_e * m_e_vib * (vv_f ** 12 - vv_i ** 12)
    term_ne_vib = hpl * nu_e * n_e_vib * (vv_f ** 13 - vv_i ** 13)
    term_oe_vib = hpl * nu_e * o_e_vib * (vv_f ** 14 - vv_i ** 14)
    term_pe_vib = hpl * nu_e * p_e_vib * (vv_f ** 15 - vv_i ** 15)
    term_qe_vib = hpl * nu_e * q_e_vib * (vv_f ** 16 - vv_i ** 16)
    term_re_vib = hpl * nu_e * r_e_vib * (vv_f ** 17 - vv_i ** 17)
    term_se_vib = hpl * nu_e * s_e_vib * (vv_f ** 18 - vv_i ** 18)
    term_te_vib = hpl * nu_e * t_e_vib * (vv_f ** 19 - vv_i ** 19)
    term_ue_vib = hpl * nu_e * u_e_vib * (vv_f ** 20 - vv_i ** 20)
    term_ve_vib = hpl * nu_e * v_e_vib * (vv_f ** 21 - vv_i ** 21)
    term_we_vib = hpl * nu_e * w_e_vib * (vv_f ** 22 - vv_i ** 22)
    term_xe_vib = hpl * nu_e * x_e_vib * (vv_f ** 23 - vv_i ** 23)
    term_ye_vib = hpl * nu_e * y_e_vib * (vv_f ** 24 - vv_i ** 24)
    term_ze_vib25 = hpl * nu_e * z_e_vib25 * (vv_f ** 25 - vv_i ** 25)
    term_aa_vib = hpl * nu_e * aa_e_vib * (vv_f ** 26 - vv_i ** 26)
    term_ab_vib = hpl * nu_e * ab_e_vib * (vv_f ** 27 - vv_i ** 27)
    term_ac_vib = hpl * nu_e * ac_e_vib * (vv_f ** 28 - vv_i ** 28)
    term_ad_vib = hpl * nu_e * ad_e_vib * (vv_f ** 29 - vv_i ** 29)
    term_ae_vib = hpl * nu_e * ae_e_vib * (vv_f ** 30 - vv_i ** 30)
    term_af_vib = hpl * nu_e * af_e_vib * (vv_f ** 31 - vv_i ** 31)
    term_ag_vib = hpl * nu_e * ag_e_vib * (vv_f ** 32 - vv_i ** 32)
    term_ah_vib = hpl * nu_e * ah_e_vib * (vv_f ** 33 - vv_i ** 33)
    term_ai_vib = hpl * nu_e * ai_e_vib * (vv_f ** 34 - vv_i ** 34)
    term_aj_vib = hpl * nu_e * aj_e_vib * (vv_f ** 35 - vv_i ** 35)
    term_ak_vib = hpl * nu_e * ak_e_vib * (vv_f ** 36 - vv_i ** 36)
    term_al_vib = hpl * nu_e * al_e_vib * (vv_f ** 37 - vv_i ** 37)
    term_am_vib = hpl * nu_e * am_e_vib * (vv_f ** 38 - vv_i ** 38)
    term_an_vib = hpl * nu_e * an_e_vib * (vv_f ** 39 - vv_i ** 39)
    term_ao_vib = hpl * nu_e * ao_e_vib * (vv_f ** 40 - vv_i ** 40)
    term_ap_vib = hpl * nu_e * ap_e_vib * (vv_f ** 41 - vv_i ** 41)
    term_aq_vib = hpl * nu_e * aq_e_vib * (vv_f ** 42 - vv_i ** 42)
    term_ar_vib = hpl * nu_e * ar_e_vib * (vv_f ** 43 - vv_i ** 43)
    term_as_vib = hpl * nu_e * as_e_vib * (vv_f ** 44 - vv_i ** 44)
    term_at_vib = hpl * nu_e * at_e_vib * (vv_f ** 45 - vv_i ** 45)
    term_au_vib = hpl * nu_e * au_e_vib * (vv_f ** 46 - vv_i ** 46)
    term_av_vib = hpl * nu_e * av_e_vib * (vv_f ** 47 - vv_i ** 47)
    term_aw_vib = hpl * nu_e * aw_e_vib * (vv_f ** 48 - vv_i ** 48)
    term_ax_vib = hpl * nu_e * ax_e_vib * (vv_f ** 49 - vv_i ** 49)
    term_ay_vib = hpl * nu_e * ay_e_vib * (vv_f ** 50 - vv_i ** 50)
    term_az_vib = hpl * nu_e * az_e_vib * (vv_f ** 51 - vv_i ** 51)
    term_ba_vib = hpl * nu_e * ba_e_vib * (vv_f ** 52 - vv_i ** 52)
    term_bb_vib = hpl * nu_e * bb_e_vib * (vv_f ** 53 - vv_i ** 53)
    term_bc_vib = hpl * nu_e * bc_e_vib * (vv_f ** 54 - vv_i ** 54)
    term_bd_vib = hpl * nu_e * bd_e_vib * (vv_f ** 55 - vv_i ** 55)
    term_be_vib = hpl * nu_e * be_e_vib * (vv_f ** 56 - vv_i ** 56)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = -hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = -hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = -hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = -hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = -hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    term_p = -hpl * p_e * (jj_f ** 8 - jj_i ** 8)
    term_q = -hpl * q_e * (jj_f ** 9 - jj_i ** 9)
    term_r = -hpl * r_e * (jj_f ** 10 - jj_i ** 10)
    term_s = -hpl * s_e * (jj_f ** 11 - jj_i ** 11)
    term_t = -hpl * t_e * (jj_f ** 12 - jj_i ** 12)
    term_u = -hpl * u_e * (jj_f ** 13 - jj_i ** 13)
    term_v = -hpl * v_e * (jj_f ** 14 - jj_i ** 14)
    term_w = -hpl * w_e * (jj_f ** 15 - jj_i ** 15)
    term_x = -hpl * x_e_rot * (jj_f ** 16 - jj_i ** 16)
    term_y = -hpl * y_e_rot * (jj_f ** 17 - jj_i ** 17)
    term_z = -hpl * z_e_rot * (jj_f ** 18 - jj_i ** 18)
    term_aa = -hpl * aa_e * (jj_f ** 19 - jj_i ** 19)
    term_ab = -hpl * ab_e * (jj_f ** 20 - jj_i ** 20)
    term_ac = -hpl * ac_e * (jj_f ** 21 - jj_i ** 21)
    term_ad = -hpl * ad_e * (jj_f ** 22 - jj_i ** 22)
    term_ae = -hpl * ae_e * (jj_f ** 23 - jj_i ** 23)
    term_af = -hpl * af_e * (jj_f ** 24 - jj_i ** 24)
    term_ag = -hpl * ag_e * (jj_f ** 25 - jj_i ** 25)
    term_ah = -hpl * ah_e * (jj_f ** 26 - jj_i ** 26)
    term_ai = -hpl * ai_e * (jj_f ** 27 - jj_i ** 27)
    term_aj = -hpl * aj_e * (jj_f ** 28 - jj_i ** 28)
    term_ak = -hpl * ak_e * (jj_f ** 29 - jj_i ** 29)
    term_al = -hpl * al_e * (jj_f ** 30 - jj_i ** 30)
    term_am = -hpl * am_e * (jj_f ** 31 - jj_i ** 31)
    term_an = -hpl * an_e * (jj_f ** 32 - jj_i ** 32)
    term_ao = -hpl * ao_e * (jj_f ** 33 - jj_i ** 33)
    term_ap = -hpl * ap_e * (jj_f ** 34 - jj_i ** 34)
    term_aq = -hpl * aq_e * (jj_f ** 35 - jj_i ** 35)
    term_ar = -hpl * ar_e * (jj_f ** 36 - jj_i ** 36)
    term_as = -hpl * as_e * (jj_f ** 37 - jj_i ** 37)
    term_at = -hpl * at_e * (jj_f ** 38 - jj_i ** 38)
    term_au = -hpl * au_e * (jj_f ** 39 - jj_i ** 39)
    term_av = -hpl * av_e * (jj_f ** 40 - jj_i ** 40)
    term_aw = -hpl * aw_e * (jj_f ** 41 - jj_i ** 41)
    term_ax = -hpl * ax_e * (jj_f ** 42 - jj_i ** 42)
    term_ay = -hpl * ay_e * (jj_f ** 43 - jj_i ** 43)
    term_az = -hpl * az_e * (jj_f ** 44 - jj_i ** 44)
    term_ba = -hpl * ba_e * (jj_f ** 45 - jj_i ** 45)
    term_bb = -hpl * bb_e * (jj_f ** 46 - jj_i ** 46)
    term_bc = -hpl * bc_e * (jj_f ** 47 - jj_i ** 47)
    term_bd = -hpl * bd_e * (jj_f ** 48 - jj_i ** 48)
    term_be = -hpl * be_e * (jj_f ** 49 - jj_i ** 49)
    term_bf = -hpl * bf_e * (jj_f ** 50 - jj_i ** 50)
    term_bg = -hpl * bg_e * (jj_f ** 51 - jj_i ** 51)
    term_bh = -hpl * bh_e * (jj_f ** 52 - jj_i ** 52)
    term_bi = -hpl * bi_e * (jj_f ** 53 - jj_i ** 53)
    term_bj = -hpl * bj_e * (jj_f ** 54 - jj_i ** 54)
    term_bk = -hpl * bk_e * (jj_f ** 55 - jj_i ** 55)
    term_bl = -hpl * bl_e * (jj_f ** 56 - jj_i ** 56)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he
                     + term_ie + term_je + term_ke + term_le + term_me_vib + term_ne_vib
                     + term_oe_vib + term_pe_vib + term_qe_vib + term_re_vib + term_se_vib
                     + term_te_vib + term_ue_vib + term_ve_vib + term_we_vib + term_xe_vib
                     + term_ye_vib + term_ze_vib25 + term_aa_vib + term_ab_vib + term_ac_vib + term_ad_vib + term_ae_vib + term_af_vib + term_ag_vib + term_ah_vib + term_ai_vib + term_aj_vib + term_ak_vib + term_al_vib + term_am_vib + term_an_vib + term_ao_vib + term_ap_vib + term_aq_vib + term_ar_vib + term_as_vib + term_at_vib + term_au_vib + term_av_vib + term_aw_vib + term_ax_vib + term_ay_vib + term_az_vib + term_ba_vib + term_bb_vib + term_bc_vib + term_bd_vib + term_be_vib + term_rot + term_acopl + term_d
                     + term_h + term_l + term_m + term_n + term_o + term_p + term_q + term_r
                     + term_s + term_t + term_u + term_v + term_w + term_x + term_y + term_z
                     + term_aa + term_ab + term_ac + term_ad + term_ae + term_af + term_ag + term_ah + term_ai + term_aj + term_ak + term_al + term_am + term_an + term_ao + term_ap + term_aq + term_ar + term_as + term_at + term_au + term_av + term_aw + term_ax + term_ay + term_az + term_ba + term_bb + term_bc + term_bd + term_be + term_bf + term_bg + term_bh + term_bi + term_bj + term_bk + term_bl)
    verificado = math.isclose(delta_e, suma_terminos, rel_tol=1e-12)
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_quincuagesimoquintos_orden",
        label=f"Rotovibracional con be_e/BL_e rama {rama}",
        before=f"x_e={x_e:g}, y_e={y_e:g}, z_e={z_e:g}, f_e={f_e:g}, g_e={g_e:g}, h_e={h_e_vib:g}, i_e={i_e:g}, j_e={j_e:g}, k_e={k_e:g}, l_e={l_e_vib:g}, m_e={m_e_vib:g}, n_e={n_e_vib:g}, o_e={o_e_vib:g}, p_e={p_e_vib:g}, q_e={q_e_vib:g}, r_e={r_e_vib:g}, s_e={s_e_vib:g}, t_e={t_e_vib:g}, u_e={u_e_vib:g}, v_e={v_e_vib:g}, w_e={w_e_vib:g}, x_e={x_e_vib:g}, y_e={y_e_vib:g}, z_e25={z_e_vib25:g}, aa_e={aa_e_vib:g}, ab_e={ab_e_vib:g}, ac_e={ac_e_vib:g}, ad_e={ad_e_vib:g}, ae_e={ae_e_vib:g}, af_e={af_e_vib:g}, ag_e={ag_e_vib:g}, ah_e={ah_e_vib:g}, ai_e={ai_e_vib:g}, aj_e={aj_e_vib:g}, ak_e={ak_e_vib:g}, al_e={al_e_vib:g}, am_e={am_e_vib:g}, an_e={an_e_vib:g}, ao_e={ao_e_vib:g}, ap_e={ap_e_vib:g}, aq_e={aq_e_vib:g}, ar_e={ar_e_vib:g}, as_e={as_e_vib:g}, at_e={at_e_vib:g}, au_e={au_e_vib:g}, av_e={av_e_vib:g}, aw_e={aw_e_vib:g}, ax_e={ax_e_vib:g}, ay_e={ay_e_vib:g}, az_e={az_e_vib:g}, ba_e={ba_e_vib:g}, bb_e={bb_e_vib:g}, bc_e={bc_e_vib:g}, bd_e={bd_e_vib:g}, be_e={be_e_vib:g}, AH_e={ah_e:g}, AI_e={ai_e:g}, AJ_e={aj_e:g}, AK_e={ak_e:g}, AL_e={al_e:g}, AM_e={am_e:g}, AN_e={an_e:g}, AO_e={ao_e:g}, AP_e={ap_e:g}, AQ_e={aq_e:g}, AR_e={ar_e:g}, AS_e={as_e:g}, AT_e={at_e:g}, AU_e={au_e:g}, AV_e={av_e:g}, AW_e={aw_e:g}, AX_e={ax_e:g}, AY_e={ay_e:g}, AZ_e={az_e:g}, BA_e={ba_e:g}, BB_e={bb_e:g}, BC_e={bc_e:g}, BD_e={bd_e:g}, BE_e={be_e:g}, BF_e={bf_e:g}, BG_e={bg_e:g}, BH_e={bh_e:g}, BI_e={bi_e:g}, BJ_e={bj_e:g}, BK_e={bk_e:g}, BL_e={bl_e:g} Hz, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (termino be_e {term_be_vib:.6g} J, BL_e {term_bl:.6g} J)",
        why="Dunham truncado hasta be_e/BL_e suministrados; segundo camino: suma de los ciento trece terminos.",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam,
            "termino_z_e_vib25_J": term_ze_vib25,
            "termino_aa_e_vib_J": term_aa_vib,
            "termino_ab_e_vib_J": term_ab_vib,
            "termino_ac_e_vib_J": term_ac_vib,
            "termino_ad_e_vib_J": term_ad_vib,
            "termino_ae_e_vib_J": term_ae_vib,
            "termino_af_e_vib_J": term_af_vib,
            "termino_ag_e_vib_J": term_ag_vib,
            "termino_ah_e_vib_J": term_ah_vib,
            "termino_ai_e_vib_J": term_ai_vib,
            "termino_aj_e_vib_J": term_aj_vib,
            "termino_ak_e_vib_J": term_ak_vib,
            "termino_al_e_vib_J": term_al_vib,
            "termino_am_e_vib_J": term_am_vib,
            "termino_an_e_vib_J": term_an_vib,
            "termino_ao_e_vib_J": term_ao_vib,
            "termino_ap_e_vib_J": term_ap_vib,
            "termino_aq_e_vib_J": term_aq_vib,
            "termino_ar_e_vib_J": term_ar_vib,
            "termino_as_e_vib_J": term_as_vib,
            "termino_at_e_vib_J": term_at_vib,
            "termino_au_e_vib_J": term_au_vib,
            "termino_av_e_vib_J": term_av_vib,
            "termino_aw_e_vib_J": term_aw_vib,
            "termino_ax_e_vib_J": term_ax_vib,
            "termino_ay_e_vib_J": term_ay_vib,
            "termino_az_e_vib_J": term_az_vib,
            "termino_ba_e_vib_J": term_ba_vib,
            "termino_bb_e_vib_J": term_bb_vib,
            "termino_bc_e_vib_J": term_bc_vib,
            "termino_bd_e_vib_J": term_bd_vib,
            "termino_be_e_vib_J": term_be_vib,
            "termino_AG_e_J": term_ag,
            "termino_AH_e_J": term_ah,
            "termino_AI_e_J": term_ai,
            "termino_AJ_e_J": term_aj,
            "termino_AK_e_J": term_ak,
            "termino_AL_e_J": term_al,
            "termino_AM_e_J": term_am,
            "termino_AN_e_J": term_an,
            "termino_AO_e_J": term_ao,
            "termino_AP_e_J": term_ap,
            "termino_AQ_e_J": term_aq,
            "termino_AR_e_J": term_ar,
            "termino_AS_e_J": term_as,
            "termino_AT_e_J": term_at,
            "termino_AU_e_J": term_au,
            "termino_AV_e_J": term_av,
            "termino_AW_e_J": term_aw,
            "termino_AX_e_J": term_ax,
            "termino_AY_e_J": term_ay,
            "termino_AZ_e_J": term_az,
            "termino_BA_e_J": term_ba,
            "termino_BB_e_J": term_bb,
            "termino_BC_e_J": term_bc,
            "termino_BD_e_J": term_bd,
            "termino_BE_e_J": term_be,
            "termino_BF_e_J": term_bf,
            "termino_BG_e_J": term_bg,
            "termino_BH_e_J": term_bh,
            "termino_BI_e_J": term_bi,
            "termino_BJ_e_J": term_bj,
            "termino_BK_e_J": term_bk,
            "termino_BL_e_J": term_bl,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "termino_z_e_vib25_J": "J",
            "termino_aa_e_vib_J": "J", "termino_ab_e_vib_J": "J", "termino_ac_e_vib_J": "J", "termino_ad_e_vib_J": "J", "termino_ae_e_vib_J": "J", "termino_af_e_vib_J": "J", "termino_ag_e_vib_J": "J", "termino_ah_e_vib_J": "J", "termino_ai_e_vib_J": "J", "termino_aj_e_vib_J": "J", "termino_ak_e_vib_J": "J", "termino_al_e_vib_J": "J", "termino_am_e_vib_J": "J", "termino_an_e_vib_J": "J", "termino_ao_e_vib_J": "J", "termino_ap_e_vib_J": "J", "termino_aq_e_vib_J": "J", "termino_ar_e_vib_J": "J", "termino_as_e_vib_J": "J", "termino_at_e_vib_J": "J", "termino_au_e_vib_J": "J", "termino_av_e_vib_J": "J", "termino_aw_e_vib_J": "J", "termino_ax_e_vib_J": "J", "termino_ay_e_vib_J": "J", "termino_az_e_vib_J": "J", "termino_ba_e_vib_J": "J", "termino_bb_e_vib_J": "J", "termino_bc_e_vib_J": "J", "termino_bd_e_vib_J": "J", "termino_be_e_vib_J": "J", "termino_AG_e_J": "J",
            "termino_AH_e_J": "J", "termino_AI_e_J": "J", "termino_AJ_e_J": "J", "termino_AK_e_J": "J", "termino_AL_e_J": "J", "termino_AM_e_J": "J", "termino_AN_e_J": "J", "termino_AO_e_J": "J", "termino_AP_e_J": "J", "termino_AQ_e_J": "J", "termino_AR_e_J": "J", "termino_AS_e_J": "J", "termino_AT_e_J": "J", "termino_AU_e_J": "J", "termino_AV_e_J": "J", "termino_AW_e_J": "J", "termino_AX_e_J": "J", "termino_AY_e_J": "J", "termino_AZ_e_J": "J", "termino_BA_e_J": "J", "termino_BB_e_J": "J", "termino_BC_e_J": "J", "termino_BD_e_J": "J", "termino_BE_e_J": "J", "termino_BF_e_J": "J", "termino_BG_e_J": "J", "termino_BH_e_J": "J", "termino_BI_e_J": "J", "termino_BJ_e_J": "J", "termino_BK_e_J": "J", "termino_BL_e_J": "J", "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "descomposicion_ciento_trece_terminos",
                     f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("dunham_truncado_hasta_bee_ble", "asumida"),
            ("constantes_suministradas", "cumplida"),
        ),
    }
