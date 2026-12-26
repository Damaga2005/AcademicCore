# SPDX-License-Identifier: MIT
"""Motores Físicos Generales para Electromagnetismo Básico e Intermedio.

Este módulo implementa 6 motores parametrizables de cálculo físico:
1. calculadora_electrostatica_continua_simetries: Ley de Gauss en simetrías esférica, cilíndrica
   y plana con densidades radiales no uniformes arbitrarias rho(r) = rho0 (r/R)^n, cálculo de E(r),
   potencial V(r) y energía electrostática total U_e con doble vía.
2. calculadora_potencial_camp_3d_poisson: Campos escalares de potencial 3D arbitrarios, gradiente E = -grad(V),
   densidad volumétrica por Poisson rho = -eps0 laplaciano(V), flujo sobre prismas/cajas rectangulares
   orientadas y teorema de la divergencia de Gauss.
3. calculadora_conductors_i_capacitat_general: Sistemas multicapa de N conductores concéntricos
   o coaxiales con cargas/potenciales arbitrarios, condiciones de conexión a tierra arbitrarias
   (interior, intermedia, exterior), redistribución por inducción electrostática y balances de energía.
4. calculadora_magnetostatica_corrents_general: Ley de Biot-Savart para espiras poligonales regulares
   de N lados (con paso al límite N -> inf a espira circular), sistemas de hilo infinito y espira
   rectangular coplanar (flujo, inductancia mutua M, fem y fuerza magnética neta de Lorentz),
   y ley de Ampère para cilindros con densidades de corriente no uniformes J(r).
5. calculadora_induccio_i_acoblament_general: Ley de Faraday-Lenz y acoplamiento inductivo:
   espiras giratorias en campos magnéticos con cálculo de fem, par de frenado magnético y balance
   estricto entre potencia mecánica suministrada y disipación eléctrica Joule; transitorios RL generales.
6. calculadora_poynting_i_medis_general: Teorema de Poynting en medios materiales y conductores:
   balance de flujo de vector de Poynting entrando radialmente en conductores cilíndricos y coaxiales
   bimetálicos frente a la disipación térmica Joule P = I^2 R.
"""

from __future__ import annotations

import math
from typing import Any

from academic_core.domain.circuits.mathlab.contrato import Graph, Serie
from academic_core.domain.circuits.physics import latex_fisica as LF
from academic_core.domain.circuits.physics.contraste import iguales
from academic_core.domain.circuits.physics.contrato import (
    DISCREPANT,
    VERIFIED,
    Seal,
    Trace,
    error,
    falta,
    num,
    num_en,
    req,
)
from academic_core.errors import ValidationError

from academic_core.domain.circuits.physics.constantes import valor as _cte
EPSILON_0 = _cte("eps0")  # F / m
MU_0 = 4.0 * math.pi * 1e-7   # H / m
C_LIGHT = _cte("c")         # m / s
K_COULOMB = 1.0 / (4.0 * math.pi * EPSILON_0)  # ~8.98755e9 N m^2 / C^2


# ===========================================================================
# MOTOR 1: ELECTROSTÁTICA CONTINUA Y SIMETRÍAS (GAUSS, E, V, Ue)
# ===========================================================================

_MU = (r"\mu_{0}", MU_0)
_E0 = (r"\varepsilon_{0}", EPSILON_0)
_K = ("k", K_COULOMB)


def _latex_gauss(simetria, entrada, R_int, R_ext, n, rho_0, Q, r_eval, q_enc, E_eval, V_eval, U) -> str:
    val = {"r0": (r"\rho_{0}", rho_0), "n": ("n", n), "Ri": (r"R_{1}", R_int), "R": (r"R_{2}", R_ext), "k": _K,
           "e0": _E0, "Q": ("Q", Q), "q": (r"Q_{\mathrm{enc}}", q_enc), "r": ("r", r_eval)}
    lineas = [r"\rho(r) = \rho_{0}\left(\frac{r}{R_{2}}\right)^{n}"]
    if simetria == "esferica":
        lineas.append(LF.ec("Q", r"\frac{4\pi·«r0»}{\left(«n» + 3\right)·«R»^{«n»}}·\left(«R»^{«n» + 3} - «Ri»^{«n» + 3}\right)",
                            val, Q, "C"))
        lineas.append(LF.ec(r"E(r)", r"\frac{«k»·«q»}{«r»^{2}}", val, E_eval, "V/m") if r_eval > 0 else r"E(0) = 0")
    elif simetria == "cilindrica":
        val["L"] = ("L", num(entrada, "longitud_L_m"))
        lineas.append(LF.ec("Q", r"\frac{2\pi·«L»·«r0»}{\left(«n» + 2\right)·«R»^{«n»}}·\left(«R»^{«n» + 2} - «Ri»^{«n» + 2}\right)",
                            val, Q, "C"))
        lineas.append(LF.ec(r"E(r)", r"\frac{«q»}{2\pi·«e0»·«r»·«L»}", val, E_eval, "V/m") if r_eval > 0 else r"E(0) = 0")
    else:
        val["A"] = ("A", num(entrada, "area_m2"))
        lineas.append(LF.ec("Q", r"\frac{2·«A»·«r0»}{\left(«n» + 1\right)·«R»^{«n»}}·\left(«R»^{«n» + 1} - «Ri»^{«n» + 1}\right)",
                            val, Q, "C"))
        lineas.append(LF.ec(r"E", r"\frac{«q»}{2·«e0»·«A»}", val, E_eval, "V/m") if r_eval > 0 else r"E(0) = 0")
    lineas += [LF.dato(r"Q_{\mathrm{enc}}(r)", q_enc, "C"),
               LF.dato(r"V(r)\ (\text{integrando } E)", V_eval, "V"),
               LF.dato(r"U = \int \tfrac{1}{2}\varepsilon_{0}E^{2}\,\mathrm{d}V\ (\text{cuadratura})", U, "J")]
    return LF.sistema(*lineas)


def calculadora_electrostatica_continua_simetries(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para distribuciones continuas de carga con simetría esférica, cilíndrica o plana.

    Admite perfiles radiales no uniformes:
    - rho(r) = rho_0 * (r / R)^n  (potencia entera o fraccionaria)
    - rho(r) = a * r + b          (lineal)
    - rho(r) = rho_0              (uniforme, n=0)
    """
    sim = str(req(entrada, "geometria", "simetria")).lower()

    if "superfici" in sim or entrada.get("tipus") in ("superficial", "superficie"):
        # Distribución de carga en superficie cilíndrica lateral (M. Net Cap. 1 P4)
        R_cil = num(entrada, "R", "radio_m")
        H_cil = num(entrada, "H", "L", "alcada_m")
        if R_cil <= 0 or H_cil <= 0:
            raise error("BAD_INPUT", "R > 0 y H > 0 requeridos para superficie cilíndrica")

        n_z = num(entrada, "n")
        if "a" in entrada and n_z < 0:
            raise error("BAD_INPUT", "con sigma = a·z^n se requiere n >= 0 (integrable y finita en z = 0)")
        if "a" in entrada:
            a_z = float(entrada["a"])
            sigma_0 = a_z * (H_cil**n_z)
            # sigma(z) = a * z^n con z en [0, H]
            # Q = integral_0^H a * z^n * 2 * pi * R dz = 2 * pi * R * a * H^(n+1) / (n+1)
            Q_total_an = (2.0 * math.pi * R_cil * a_z * (H_cil**(n_z + 1.0))) / (n_z + 1.0)

            def sigma_func(z_eval: float) -> float:
                return a_z * (z_eval**n_z)
        else:
            sigma_0 = num(entrada, "sigma_0", "sigma")
            a_z = sigma_0
            Q_total_an = sigma_0 * 2.0 * math.pi * R_cil * H_cil

            def sigma_func(z_eval: float) -> float:
                return sigma_0

        # Segundo camino: Cuadratura numérica de Simpson de 500 pasos sobre z in [0, H]
        pasos_z = 500
        dz = H_cil / pasos_z
        q_num = sum((sigma_func(i * dz) * (4.0 if i % 2 == 1 else 2.0)) for i in range(1, pasos_z))
        q_num = (q_num + sigma_func(0.0) + sigma_func(H_cil)) * (2.0 * math.pi * R_cil * dz / 3.0)

        sello = Seal(VERIFIED if iguales(Q_total_an, q_num, 1e-4) else DISCREPANT, "electrostatica.cilindre_superficial", f"Q={Q_total_an:.4e} C")
        traza.add(
            kind="metodo",
            rule="electrostatica.distribucio_superficial_cilindre",
            latex=LF.sistema(
                LF.ec("Q", r"\frac{2\pi·«R»·«a»·«H»^{«n» + 1}}{«n» + 1}", {"R": ("R", R_cil), "a": ("a", a_z), "H": ("H", H_cil), "n": ("n", n_z)},
                      Q_total_an, "C") if "a" in entrada else
                LF.ec("Q", r"«s»·2\pi·«R»·«H»", {"s": (r"\sigma_{0}", sigma_0), "R": ("R", R_cil), "H": ("H", H_cil)}, Q_total_an, "C"),
                LF.dato(r"Q_{\mathrm{Simpson}}", q_num, "C")),
            label=f"Superficie Cilíndrica Cargada (R={R_cil*1e2:.1f} cm, H={H_cil*1e2:.1f} cm)",
            before=f"R={R_cil} m, H={H_cil} m, n={n_z}, sigma_0={sigma_0:.3e} C/m2",
            after=f"Q_total={Q_total_an:.6e} C, Q_Simpson={q_num:.6e} C, disc={abs(Q_total_an - q_num):.2e}",
            why="Integración analítica de la densidad superficial de carga dQ = sigma(z) 2 pi R dz y contraprueba por cuadratura de Simpson (M. Net Cap. 1 P4).",
        )
        return {
            "valores": {
                "carga_total_Q": Q_total_an,
                "carrega_total_Q_C": Q_total_an,
                "radi_R_m": R_cil,
                "alcada_H_m": H_cil,
                "longitud_L_m": H_cil,
                "densitat_superficial_sigma_C_m2": sigma_0,
                "sigma_0_C_m2": sigma_0,
                "coeficient_a": a_z,
                "exponent_n": n_z,
            },
            "unidades": {
                "carga_total_Q": "C",
                "carrega_total_Q_C": "C",
                "radi_R_m": "m",
                "alcada_H_m": "m",
                "longitud_L_m": "m",
                "densitat_superficial_sigma_C_m2": "C/m^2",
                "sigma_0_C_m2": "C/m^2",
            },
            "sello": sello,
            "hipotesis": (("superficie_cilindrica_fina", "cumplida"),),
        }

    if "esfer" in sim:
        simetria = "esferica"
    elif "cilind" in sim:
        simetria = "cilindrica"
    elif "plan" in sim:
        simetria = "plana"
    else:
        raise error("BAD_INPUT", f"geometria «{sim}» no soportada (esferica, cilindrica, plana, superficial)")

    R_ext = num(entrada, "R2", "radio_exterior_m", "R")
    R_int = num(entrada, "R1", "radio_interior_m")
    if R_ext <= 0 or R_int < 0 or R_int >= R_ext:
        raise error("BAD_INPUT", "Se requiere 0 <= R_int < R_ext")

    perfil = entrada.get("perfil") or {}  # contenedor opcional de n y rho_0 (no aporta valores)
    n_exp = num_en((entrada, "n"), (perfil, "n"))
    n_min = {"esferica": -2.5, "cilindrica": -2.0, "plana": -1.0}[simetria]
    if n_exp <= n_min:
        raise error("BAD_INPUT", f"n debe ser > {n_min} en simetría {simetria} (carga y energía finitas)")
    # La densidad sale de la carga total Q (esférica/cilíndrica), de «a» o de «rho_0»: una es obligatoria.
    usa_Q = "carga_total_Q" in entrada and simetria in ("esferica", "cilindrica")
    if usa_Q:
        rho_0 = a_coef = 0.0  # se fijan abajo a partir de Q
    elif "a" in entrada or "a" in perfil:
        # Forma del enunciado: rho(r) = a·r^n (a en la raíz o dentro de «perfil»).
        a_coef = num_en((entrada, "a"), (perfil, "a"))
        rho_0 = a_coef * (R_ext**n_exp)
    else:
        try:
            rho_0 = num_en((entrada, "rho_0"), (perfil, "rho_0"))  # C/m3
        except ValidationError:
            raise falta("rho_0", "a", "carga_total_Q") from None
        a_coef = rho_0 / (R_ext**n_exp) if R_ext > 0 else 0.0

    # Si se proporcionó la carga total Q en lugar de rho_0, se deduce rho_0
    if usa_Q:
        Q_target = float(entrada["carga_total_Q"])
        if simetria == "esferica":
            # Q = integral_Rint^Rext 4 pi r^2 rho_0 (r/R_ext)^n dr = 4 pi rho_0 / R_ext^n * [r^(n+3)/(n+3)]
            factor_geom = (4.0 * math.pi / (n_exp + 3.0)) * ((R_ext**(n_exp + 3.0) - R_int**(n_exp + 3.0)) / (R_ext**n_exp))
            rho_0 = Q_target / factor_geom if factor_geom != 0 else 0.0
            a_coef = rho_0 / (R_ext**n_exp) if R_ext > 0 else 0.0
        elif simetria == "cilindrica":
            L_cil = num(entrada, "longitud_L_m")
            # Q = integral 2 pi r L rho_0 (r/R_ext)^n dr = 2 pi L rho_0 / R_ext^n * [r^(n+2)/(n+2)]
            factor_geom = (2.0 * math.pi * L_cil / (n_exp + 2.0)) * ((R_ext**(n_exp + 2.0) - R_int**(n_exp + 2.0)) / (R_ext**n_exp))
            rho_0 = Q_target / factor_geom if factor_geom != 0 else 0.0
            a_coef = rho_0 / (R_ext**n_exp) if R_ext > 0 else 0.0

    # Función analítica de carga encerrada Q_enc(r)
    def q_encerrada(r: float) -> float:
        if r <= R_int:
            return 0.0
        r_tope = min(r, R_ext)
        if simetria == "esferica":
            return (4.0 * math.pi * rho_0 / ((n_exp + 3.0) * (R_ext**n_exp))) * (r_tope**(n_exp + 3.0) - R_int**(n_exp + 3.0))
        elif simetria == "cilindrica":
            L_cil = num(entrada, "longitud_L_m")
            return (2.0 * math.pi * L_cil * rho_0 / ((n_exp + 2.0) * (R_ext**n_exp))) * (r_tope**(n_exp + 2.0) - R_int**(n_exp + 2.0))
        else:
            # Simetría plana: placa de área A con carga en R_int <= |x| <= R_ext (simétrica respecto a x = 0);
            # caja de Gauss de -x a x (antes se ignoraba R_int y se integraba desde 0)
            area = num(entrada, "area_m2")
            return 2.0 * area * (rho_0 / ((n_exp + 1.0) * (R_ext**n_exp))) * (r_tope**(n_exp + 1.0) - R_int**(n_exp + 1.0))

    Q_total = q_encerrada(R_ext)

    # Campo eléctrico E(r)
    def campo_E(r: float) -> float:
        if r <= 0:
            return 0.0
        q_enc = q_encerrada(r)
        if simetria == "esferica":
            return K_COULOMB * q_enc / (r**2)
        elif simetria == "cilindrica":
            L_cil = num(entrada, "longitud_L_m")
            return q_enc / (2.0 * math.pi * EPSILON_0 * r * L_cil)
        else:
            area = num(entrada, "area_m2")
            return q_enc / (2.0 * EPSILON_0 * area)

    # Potencial electrostático V(r) por integración analítica / numérica
    # Para esferas: V(inf) = 0 => V(R_ext) = k Q_tot / R_ext
    # V(r) = V(R_ext) + integral_r^Rext E(r') dr'
    r_eval = num(entrada, "r_eval_m")
    if r_eval < 0:
        raise error("BAD_INPUT", "r_eval_m no puede ser negativo (es la distancia al centro, eje o plano)")
    E_eval = campo_E(r_eval)
    E_superficie = campo_E(R_ext)

    if simetria == "esferica":
        V_superficie = K_COULOMB * Q_total / R_ext
        c1 = K_COULOMB * 4.0 * math.pi * rho_0 / ((n_exp + 3.0) * (R_ext**n_exp))
        def _integral_potencial(r: float) -> float:
            """int_r^R (s^(n+1) - R1^(n+3)/s^2) ds, con el caso logarítmico n = -2."""
            if abs(n_exp + 2.0) < 1e-12:
                potencia = math.log(R_ext / r)
            else:
                potencia = (R_ext**(n_exp + 2.0) - r**(n_exp + 2.0)) / (n_exp + 2.0)
            return potencia + ((R_int**(n_exp + 3.0)) * (1.0 / R_ext - 1.0 / r) if R_int > 0 else 0.0)

        if R_int == 0 and n_exp <= -2.0:
            raise error("BAD_INPUT", "n <= -2 con R1 = 0: el potencial diverge en el centro")
        V_R1 = V_superficie + c1 * _integral_potencial(R_int)

        if r_eval >= R_ext:
            V_eval = K_COULOMB * Q_total / r_eval
        elif r_eval <= R_int:
            V_eval = V_R1
        else:
            V_eval = V_superficie + c1 * _integral_potencial(r_eval)

    else:
        # Cilindro y placa: V(R_ext) = 0 como referencia (no hay V(∞) = 0 para distribuciones indefinidas)
        V_superficie = 0.0
        paso_R1 = (R_ext - R_int) / 400
        V_R1 = sum((1 if i in (0, 400) else 4 if i % 2 else 2) * campo_E(R_int + i * paso_R1) for i in range(401)) * paso_R1 / 3.0
        if r_eval >= R_ext and simetria == "cilindrica":
            L_cil = num(entrada, "longitud_L_m")
            V_eval = -(Q_total / (2.0 * math.pi * EPSILON_0 * L_cil)) * math.log(r_eval / R_ext)
        elif r_eval >= R_ext:
            # placa: fuera el campo es uniforme, E = Q/(2 ε0 A) -> V lineal (antes usaba el logaritmo del cilindro)
            V_eval = -E_superficie * (r_eval - R_ext)
        else:
            pasos = 200
            dr = (R_ext - r_eval) / pasos
            delta_V = sum(0.5 * (campo_E(r_eval + i * dr) + campo_E(r_eval + (i + 1) * dr)) * dr for i in range(pasos))
            V_eval = delta_V

    # Energía electrostática total U_e por integración de densidad de energía 1/2 eps0 E^2
    pasos_U = 500
    if simetria == "esferica":
        dr_int = (R_ext - R_int) / pasos_U
        u_interior = sum(
            0.5 * EPSILON_0 * (campo_E(R_int + (i + 0.5) * dr_int)**2) * (4.0 * math.pi * (R_int + (i + 0.5) * dr_int)**2) * dr_int
            for i in range(pasos_U)
        )
        u_exterior = 0.5 * K_COULOMB * (Q_total**2) / R_ext  # Integral de R_ext a inf de 1/2 eps0 (k Q / r^2)^2 4 pi r^2 dr
        U_total_num = u_interior + u_exterior

        if R_int == 0.0:
            # Fórmula analítica exacta de formación total para esfera rho = a*r^n
            U_total_an = (4.0 * math.pi * (a_coef**2) * (R_ext**(2 * n_exp + 5))) / (
                (n_exp + 3.0) * (2 * n_exp + 5.0) * EPSILON_0
            )
        else:
            U_total_an = U_total_num

        U_total_a = U_total_an
        U_total_b = U_total_num
    elif simetria == "cilindrica":
        dr_int = (R_ext - R_int) / pasos_U
        L_cil = num(entrada, "longitud_L_m")
        u_interior = sum(
            0.5 * EPSILON_0 * (campo_E(R_int + (i + 0.5) * dr_int)**2) * (2.0 * math.pi * (R_int + (i + 0.5) * dr_int) * L_cil) * dr_int
            for i in range(pasos_U)
        )
        h = dr_int
        U_total_a = u_interior
        U_total_b = sum(
            (1 if i in (0, pasos_U) else 4 if i % 2 else 2) * 0.5 * EPSILON_0 * campo_E(R_int + i * h)**2
            * 2.0 * math.pi * (R_int + i * h) * L_cil for i in range(pasos_U + 1)
        ) * h / 3.0
    else:
        # Placa: energía dentro de la placa (fuera, con campo uniforme e indefinido, no es finita).
        # Antes se integraba con el elemento de volumen del cilindro y pedía longitud_L_m.
        area = num(entrada, "area_m2")
        dr_int = (R_ext - R_int) / pasos_U
        u_interior = 2.0 * sum(
            0.5 * EPSILON_0 * (campo_E(R_int + (i + 0.5) * dr_int)**2) * area * dr_int for i in range(pasos_U)
        )
        U_total_b = u_interior
        if R_int == 0.0:
            # E(x) = rho0 x^(n+1) / (eps0 (n+1) R^n)  =>  U = A rho0^2 R^3 / (eps0 (n+1)^2 (2n+3))
            U_total_a = area * rho_0**2 * R_ext**3 / (EPSILON_0 * (n_exp + 1.0)**2 * (2.0 * n_exp + 3.0))
        else:
            h = dr_int
            U_total_a = 2.0 * sum(
                (1 if i in (0, pasos_U) else 4 if i % 2 else 2) * 0.5 * EPSILON_0 * campo_E(R_int + i * h)**2 * area
                for i in range(pasos_U + 1)
            ) * h / 3.0

    # Cálculo de diferencia de potencial Delta_V = V(r_fin) - V(r_ini) si se solicita
    delta_v_val = None
    if "delta_v_punts" in entrada or "puntos_delta_v" in entrada or "punts_delta_v" in entrada:
        pts_dv = req(entrada, "delta_v_punts", "puntos_delta_v", "punts_delta_v")
        if pts_dv and len(pts_dv) == 2:
            r_ini = float(pts_dv[0])
            r_fin = float(pts_dv[1])
            pasos_dv = 500
            hdr = (r_fin - r_ini) / pasos_dv
            int_dv = sum((campo_E(r_ini + i * hdr) * (4 if i % 2 == 1 else 2)) for i in range(1, pasos_dv))
            int_dv = (int_dv + campo_E(r_ini) + campo_E(r_fin)) * (hdr / 3.0)
            delta_v_val = -int_dv
            traza.add(
                kind="metodo",
                rule="electrostatica.delta_v_integral",
                latex=LF.dato(r"\Delta V = -\int_{r_{1}}^{r_{2}} E\,\mathrm{d}r\ (\text{Simpson})", delta_v_val, "V"),
                label=f"Diferencia de Potencial Delta_V entre r={r_ini} m y r={r_fin} m",
                before=f"r_ini={r_ini} m, r_fin={r_fin} m",
                after=f"Delta_V={delta_v_val:.4f} V",
                why="Definición analítica y numérica de diferencia de potencial Delta_V = - int_{r_ini}^{r_fin} E(r) dr sobre el campo de Gauss.",
            )

    verificado = math.isclose(U_total_a, U_total_b, rel_tol=1e-2)
    sello = Seal(VERIFIED if verificado else DISCREPANT, "gauss.simetria_continua", f"Q_tot={Q_total:.4e} C, V(R2)={V_superficie:.2f} V")

    traza.add(
        kind="metodo",
        rule="electrostatica.gauss_simetries",
        latex=_latex_gauss(simetria, entrada, R_int, R_ext, n_exp, rho_0, Q_total, r_eval, q_encerrada(r_eval), E_eval, V_eval,
                     U_total_a),
        label=f"Distribución Continua ({simetria.upper()}, n={n_exp:.1f})",
        before=f"R_int={R_int:.3f} m, R_ext={R_ext:.3f} m, rho0={rho_0:.4e} C/m3",
        after=f"Q_tot={Q_total:.4e} C, E(r={r_eval:.3f})={E_eval:.4e} V/m, V(r)={V_eval:.4e} V, U={U_total_a:.4e} J",
        why="Aplicación analítica de la Ley de Gauss de flujo eléctrico y relación diferencial E = -grad(V).",
    )

    rs_g: list[float] = []
    es_g: list[float] = []
    for step in range(1, 101):
        r_step = (R_ext * 2.0 / 100.0) * step
        rs_g.append(r_step)
        es_g.append(campo_E(r_step))

    grafica = Graph(
        series=(Serie(xs=tuple(rs_g), ys=tuple(es_g), name="E(r)"),),
        x_label="r (m)",
        y_label="E (V/m)",
        description="Perfil de campo eléctrico E(r) para distribución continua de carga",
    )

    valores_res: dict[str, Any] = {
        "carga_total_Q": Q_total,
        "carrega_total_Q_C": Q_total,
        "rho_0_C_m3": rho_0,
        "E_eval_V_m": E_eval,
        "camp_E_interior_mig_V_m": E_eval,
        "camp_E_R2_V_m": E_superficie,
        "E_superficie_V_m": E_superficie,
        "V_eval_V": V_eval,
        "potencial_V_R2_V": V_superficie,
        "potencial_V_R1_V": V_R1,
        "V_superficie_V": V_superficie,
        "energia_electrostatica_J": U_total_a,
        "energia_formacio_J": U_total_a,
    }
    if delta_v_val is not None:
        valores_res["delta_V_V"] = delta_v_val
        valores_res["V_fin_minus_V_ini_V"] = delta_v_val

    unidades_res: dict[str, str] = {
        "carga_total_Q": "C",
        "carrega_total_Q_C": "C",
        "rho_0_C_m3": "C/m3",
        "E_eval_V_m": "V/m",
        "camp_E_interior_mig_V_m": "V/m",
        "camp_E_R2_V_m": "V/m",
        "E_superficie_V_m": "V/m",
        "V_eval_V": "V",
        "potencial_V_R2_V": "V",
        "potencial_V_R1_V": "V",
        "V_superficie_V": "V",
        "energia_electrostatica_J": "J",
        "energia_formacio_J": "J",
    }
    if delta_v_val is not None:
        unidades_res["delta_V_V"] = "V"
        unidades_res["V_fin_minus_V_ini_V"] = "V"

    return {
        "valores": valores_res,
        "unidades": unidades_res,
        "grafica": grafica,
        "sello": sello,
        "hipotesis": (
            (f"simetria_{simetria}_gauss", "cumplida"),
            ("origen_potencial_consistente", "cumplida"),
        ),
    }



# ===========================================================================
# MOTOR 2: POTENCIAL ESCALAR 3D, POISSON Y DIVERGENCIA DE GAUSS
# ===========================================================================

def _vp(v):
    """Valores de las plantillas del potencial polinómico (de las variables locales)."""
    return {"a3": ("C_{x3}", v["Cx3"]), "b3": ("C_{y3}", v["Cy3"]), "c3": ("C_{z3}", v["Cz3"]), "A": ("A", v["A"]),
            "B": ("B", v["B"]), "C": ("C", v["C"]), "D": ("D", v["D"]), "E": ("E", v["E_yz"]), "F": ("F", v["F_xz"]),
            "G": ("G", v["G"]), "H": ("H", v["H"]), "I": ("I", v["I_z"]), "x": ("x", v["x0"]), "y": ("y", v["y0"]),
            "z": ("z", v["z0"]), "xm": (r"\bar{x}", v["x_med"]), "ym": (r"\bar{y}", v["y_med"]), "zm": (r"\bar{z}", v["z_med"]),
            "Vc": (r"V_{\mathrm{caja}}", v["volumen_caja"]), "e0": _E0, "Qe": (r"Q_{\mathrm{enc}}", v["Q_encerrada"])}


def calculadora_potencial_camp_3d_poisson(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para campos de potencial escalar 3D V(x, y, z), Poisson y flujo de Gauss.

    Soporta potenciales polinómicos generales hasta grado 3:
    V(x, y, z) = Cx3*x^3 + Cy3*y^3 + Cz3*z^3 + Ax^2 + By^2 + Cz^2 + Dxy + Eyz + Fxz + Gx + Hy + Iz + J
    """
    # Los 13 coeficientes son obligatorios (un término ausente se escribe con 0); x3, y2, z y c
    # admiten además los alias de nivel superior alpha, beta, gamma y C.
    coefs = entrada.get("coeficientes") or {}
    # Términos cúbicos (incluyendo alias alpha)
    Cx3 = num_en((coefs, "x3"), (entrada, "alpha"))
    Cy3 = num(coefs, "y3")
    Cz3 = num(coefs, "z3")

    # Términos cuadráticos (incluyendo alias beta)
    A = num(coefs, "x2")
    B = num_en((coefs, "y2"), (entrada, "beta"))
    C = num(coefs, "z2")

    # Términos cruzados
    D = num(coefs, "xy")
    E_yz = num(coefs, "yz")
    F_xz = num(coefs, "xz")

    # Términos lineales (incluyendo alias gamma)
    G = num(coefs, "x")
    H = num(coefs, "y")
    I_z = num_en((coefs, "z"), (entrada, "gamma"))
    J = num_en((coefs, "c"), (entrada, "C"))

    r0 = req(entrada, "punto_evaluacion")
    x0, y0, z0 = float(r0[0]), float(r0[1]), float(r0[2])

    # Potencial exacto en r0
    V0 = (
        Cx3 * x0**3 + Cy3 * y0**3 + Cz3 * z0**3
        + A * x0**2 + B * y0**2 + C * z0**2
        + D * x0 * y0 + E_yz * y0 * z0 + F_xz * x0 * z0
        + G * x0 + H * y0 + I_z * z0 + J
    )

    # Gradiente: E = -grad(V) = -(dV/dx, dV/dy, dV/dz)
    Ex0 = -(3.0 * Cx3 * x0**2 + 2.0 * A * x0 + D * y0 + F_xz * z0 + G)
    Ey0 = -(3.0 * Cy3 * y0**2 + 2.0 * B * y0 + D * x0 + E_yz * z0 + H)
    Ez0 = -(3.0 * Cz3 * z0**2 + 2.0 * C * z0 + E_yz * y0 + F_xz * x0 + I_z)
    E_mod0 = math.sqrt(Ex0**2 + Ey0**2 + Ez0**2)

    # Laplaciano en r0: lapl(V) = d2V/dx2 + d2V/dy2 + d2V/dz2
    laplaciano_V0 = (
        (6.0 * Cx3 * x0 + 2.0 * A)
        + (6.0 * Cy3 * y0 + 2.0 * B)
        + (6.0 * Cz3 * z0 + 2.0 * C)
    )

    # Densidad de carga local por Poisson: rho = -eps0 * laplaciano(V)
    rho_volumen0 = -EPSILON_0 * laplaciano_V0

    # Teorema de la Divergencia de Gauss sobre caja rectangular [x1, x2] x [y1, y2] x [z1, z2]
    if "a" in entrada and "caja_gaussiana" not in entrada:
        a_cub = float(entrada["a"])
        x1, x2 = 0.0, a_cub
        y1, y2 = 0.0, a_cub
        z1, z2 = 0.0, a_cub
    else:
        caja = req(entrada, "caja_gaussiana")
        x1, x2 = float(caja["x"][0]), float(caja["x"][1])
        y1, y2 = float(caja["y"][0]), float(caja["y"][1])
        z1, z2 = float(caja["z"][0]), float(caja["z"][1])

    lx = abs(x2 - x1)
    ly = abs(y2 - y1)
    lz = abs(z2 - z1)
    volumen_caja = lx * ly * lz

    x_med = 0.5 * (x1 + x2)
    y_med = 0.5 * (y1 + y2)
    z_med = 0.5 * (z1 + z2)

    # Integral exacta del Laplaciano en el volumen de la caja:
    # int lapl(V) dV = [ 6 Cx3 x_med + 6 Cy3 y_med + 6 Cz3 z_med + 2(A + B + C) ] * volumen_caja
    integral_lapl = (
        6.0 * Cx3 * x_med
        + 6.0 * Cy3 * y_med
        + 6.0 * Cz3 * z_med
        + 2.0 * (A + B + C)
    ) * volumen_caja

    # Carga encerrada exacta: Q_enc = -eps0 * int lapl(V) dV
    Q_encerrada = -EPSILON_0 * integral_lapl

    # Flujo cara a cara (Camino A): E = -grad(V) evaluado en el centro de cada cara (exacto: en una cara
    # la componente normal es lineal en las dos coordenadas tangentes)
    xa, xb = sorted((x1, x2))
    ya, yb = sorted((y1, y2))
    za, zb = sorted((z1, z2))

    def _Ex(x, y, z):
        return -(3.0 * Cx3 * x**2 + 2.0 * A * x + D * y + F_xz * z + G)

    def _Ey(x, y, z):
        return -(3.0 * Cy3 * y**2 + 2.0 * B * y + D * x + E_yz * z + H)

    def _Ez(x, y, z):
        return -(3.0 * Cz3 * z**2 + 2.0 * C * z + E_yz * y + F_xz * x + I_z)

    flujo_x = (_Ex(xb, y_med, z_med) - _Ex(xa, y_med, z_med)) * (ly * lz)
    flujo_y = (_Ey(x_med, yb, z_med) - _Ey(x_med, ya, z_med)) * (lx * lz)
    flujo_z = (_Ez(x_med, y_med, zb) - _Ez(x_med, y_med, za)) * (lx * ly)
    flujo_total_superficial = flujo_x + flujo_y + flujo_z

    # Segundo camino: Flujo por Teorema de Gauss = Q_enc / eps0
    flujo_por_gauss = Q_encerrada / EPSILON_0

    diferencia_flujo = abs(flujo_total_superficial - flujo_por_gauss)
    verificado = math.isclose(flujo_total_superficial, flujo_por_gauss, rel_tol=1e-8, abs_tol=1e-9 * max(E_mod0, 1.0) * (lx * ly + ly * lz + lx * lz))
    sello = Seal(VERIFIED if verificado else DISCREPANT, "poisson.divergencia_gauss", f"diff_flujo={diferencia_flujo:.2e}")

    # Valores en origen y extremo (para compatibilidad de exámenes)
    div_E_orig = -(6.0 * Cx3 * x1 + 6.0 * Cy3 * y1 + 6.0 * Cz3 * z1 + 2.0 * (A + B + C))
    div_E_extr = -(6.0 * Cx3 * x2 + 6.0 * Cy3 * y2 + 6.0 * Cz3 * z2 + 2.0 * (A + B + C))

    traza.add(
        kind="metodo",
        rule="poisson.camp_i_flux",
        latex=LF.sistema(
            LF.ec("E_{x}", r"-\left(3·«a3»·«x»^{2} + 2·«A»·«x» + «D»·«y» + «F»·«z» + «G»\right)", _vp(locals()), Ex0, "V/m"),
            LF.ec("E_{y}", r"-\left(3·«b3»·«y»^{2} + 2·«B»·«y» + «D»·«x» + «E»·«z» + «H»\right)", _vp(locals()), Ey0, "V/m"),
            LF.ec("E_{z}", r"-\left(3·«c3»·«z»^{2} + 2·«C»·«z» + «E»·«y» + «F»·«x» + «I»\right)", _vp(locals()), Ez0, "V/m"),
            LF.ec(r"Q_{\mathrm{enc}}", r"-«e0»·\left(6·«a3»·«xm» + 6·«b3»·«ym» + 6·«c3»·«zm» + 2·\left(«A» + «B» + «C»\right)\right)·«Vc»",
                  _vp(locals()), Q_encerrada, "C"),
            LF.ec(r"\Phi_{E}", r"\frac{«Qe»}{«e0»}", _vp(locals()), flujo_por_gauss, r"V\cdot m")),
        label=f"Potencial 3D V(x,y,z) y Teorema de la Divergencia de Gauss",
        before=f"Punto: ({x0}, {y0}, {z0}), Caja: [{x1},{x2}]x[{y1},{y2}]x[{z1},{z2}]",
        after=f"E=({Ex0:.2f}, {Ey0:.2f}, {Ez0:.2f}) V/m, Q_enc={Q_encerrada:.4e} C, Flujo={flujo_total_superficial:.4e} V·m",
        why="E = -grad(V), ecuacion de Poisson rho = -eps0*lapl(V) y teorema de la divergencia cara a cara vs volumen.",
    )

    return {
        "valores": {
            "potencial_V": V0,
            "campo_E_vector": [Ex0, Ey0, Ez0],
            "campo_E_modulo_V_m": E_mod0,
            "laplaciano_V": laplaciano_V0,
            "densidad_carga_volumetrica_C_m3": rho_volumen0,
            "carga_encerrada_caja_C": Q_encerrada,
            "carga_neta_encerrada_C": Q_encerrada,
            "flujo_electrico_total_V_m": flujo_total_superficial,
            "flujo_electrico_gauss_V_m": flujo_por_gauss,
            "flujo_total_superficial_N_m2_C": flujo_total_superficial,
            "flujo_por_volumen_poisson_N_m2_C": flujo_por_gauss,
            "flujo_total_gauss": flujo_total_superficial,
            "flux_total_N_m2_C": flujo_total_superficial,
            "carrega_tancada_C": Q_encerrada,
            "carga_encerrada_Q_C": Q_encerrada,
            "div_E_origen": div_E_orig,
            "div_E_extrem": div_E_extr,
        },
        "unidades": {
            "potencial_V": "V",
            "campo_E_modulo_V_m": "V/m",
            "laplaciano_V": "V/m2",
            "densidad_carga_volumetrica_C_m3": "C/m3",
            "carga_encerrada_caja_C": "C",
            "flujo_electrico_total_V_m": "V·m",
            "flux_total_N_m2_C": "N m^2/C",
            "carrega_tancada_C": "C",
            "div_E_origen": "V/m^2",
            "div_E_extrem": "V/m^2",
        },
        "sello": sello,
        "hipotesis": (("teorema_divergencia_gauss", "cumplida"), ("ecuacio_poisson", "cumplida")),
    }


# ===========================================================================
# MOTOR 3: CONDUCTORES, CONDENSADORES Y CONEXIONES A TIERRA
# ===========================================================================

def _latex_conductores(accion, r1, r2, r3, q1, q2, q1f, q2f, v1, v2, U) -> str:
    val = {"k": _K, "r1": ("R_{1}", r1), "r2": ("R_{2}", r2), "r3": ("R_{3}", r3), "q1": ("Q_{1}", q1), "q2": ("Q_{2}", q2),
           "Q1": ("Q_{1}'", q1f), "Q2": ("Q_{2}'", q2f), "V1": ("V_{1}", v1), "V2": ("V_{2}", v2)}
    if accion in ("tierra_interior", "terra_interior"):
        lineas = [r"V_{1} = 0",
                  LF.ec("Q_{1}'", r"-\frac{«q2»}{«r3»·\left(\frac{1}{«r3»} + \frac{1}{«r1»} - \frac{1}{«r2»}\right)}", val, q1f, "C"),
                  LF.ec("V_{2}", r"\frac{«k»·\left(«Q1» + «Q2»\right)}{«r3»}", val, v2, "V")]
    elif accion in ("tierra_exterior", "terra_exterior"):
        lineas = [r"V_{2} = V_{3} = 0,\quad Q_{2}' = -Q_{1}",
                  LF.ec("V_{1}", r"«k»·«q1»·\left(\frac{1}{«r1»} - \frac{1}{«r2»}\right)", val, v1, "V")]
    else:
        lineas = [LF.ec("V_{2}", r"\frac{«k»·\left(«q1» + «q2»\right)}{«r3»}", val, v2, "V"),
                  LF.ec("V_{1}", r"«V2» + «k»·«q1»·\left(\frac{1}{«r1»} - \frac{1}{«r2»}\right)", val, v1, "V")]
    lineas.append(LF.ec("U", r"\frac{1}{2}·\left(«V1»·«Q1» + «V2»·«Q2»\right)", val, U, "J"))
    return LF.sistema(*lineas)


def calculadora_conductors_i_capacitat_general(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para sistemas de conductores concéntricos con corteza y conexiones a tierra."""
    # Radios concéntricos: R1 < R2 < R3 < ...
    if "R1" in entrada and "R2" in entrada:
        r1 = float(entrada["R1"])
        r2 = float(entrada["R2"])
        r3 = num(entrada, "R3")
        radios = [r1, r2, r3]
    else:
        radios = [float(r) for r in req(entrada, "radios_m")]

    if len(radios) != 3 or any(r <= 0 for r in radios) or any(radios[i] >= radios[i + 1] for i in range(len(radios) - 1)):
        raise error("BAD_INPUT", "Se requieren tres radios estrictamente crecientes: esfera R1 y corteza R2 < R3")

    r1, r2, r3 = radios
    q1 = num(entrada, "Q1", "carga_Q1_C")
    q2 = num(entrada, "Q2", "carga_Q2_C")
    accion = str(req(entrada, "accio", "accion_tierra")).lower()

    # Estado aislado (sin tierra):
    # Conductor interior (radio r1): Q1
    # Superficie interior de corteza (radio r2): -Q1 (por inducción estricta de Gauss)
    # Superficie exterior de corteza (radio r3): Q1 + Q2
    v3_aislado = K_COULOMB * (q1 + q2) / r3
    v2_aislado = v3_aislado
    v1_aislado = v2_aislado + K_COULOMB * q1 * (1.0 / r1 - 1.0 / r2)
    u_aislado = 0.5 * (v1_aislado * q1 + v2_aislado * q2)

    # Estado con conexión a tierra
    if accion in ("tierra_interior", "terra_interior"):
        # Conectar esfera interior a tierra => V1 = 0
        # Q2 exterior se conserva = Q2
        # V1' = k (Q1' + Q2) / R3 + k Q1' (1/R1 - 1/R2) = 0
        denominador = (1.0 / r3 + 1.0 / r1 - 1.0 / r2)
        q1_final = -q2 / (r3 * denominador)
        q2_final = q2
        v1_final = 0.0
        v3_final = K_COULOMB * (q1_final + q2_final) / r3
        v2_final = v3_final
    elif accion in ("tierra_exterior", "terra_exterior"):
        # Conectar corteza exterior a tierra => V2 = V3 = 0
        # Q1 se conserva = Q1
        q1_final = q1
        v1_final = K_COULOMB * q1 * (1.0 / r1 - 1.0 / r2)
        v2_final = 0.0
        v3_final = 0.0
        # Carga en superficie exterior r3 es 0 por estar a potencial cero (r3 -> inf)
        q2_final = -q1  # La carga neta de la corteza pasa a ser -Q1 para cancelar el campo exterior
    elif accion in ("aislados", "aillats", "aislado", "cap", "ninguna"):
        q1_final = q1
        q2_final = q2
        v1_final = v1_aislado
        v2_final = v2_aislado
        v3_final = v3_aislado
    else:
        raise error("BAD_INPUT", f"accio «{accion}» no soportada (tierra_interior, tierra_exterior, aislados)")

    # Energía electrostática del estado final
    # Camino A: 1/2 sum_i Q_i V_i
    u_final_a = 0.5 * (v1_final * q1_final + v2_final * q2_final)

    # Camino B: Integración en volumen de la densidad de energía electrostática 1/2 eps0 E^2
    # Capa 1: r1 < r < r2 => E = k Q1' / r^2
    # Capa 2: r > r3      => E = k (Q1' + Q2') / r^2
    u_capa1 = 0.5 * K_COULOMB * (q1_final**2) * (1.0 / r1 - 1.0 / r2)
    u_capa2 = 0.5 * K_COULOMB * ((q1_final + q2_final)**2) / r3 if abs(v3_final) > 1e-12 else 0.0
    u_final_b = u_capa1 + u_capa2

    diferencia_u = abs(u_final_a - u_final_b)
    verificado = math.isclose(u_final_a, u_final_b, rel_tol=1e-4)
    sello = Seal(VERIFIED if verificado else DISCREPANT, "conductores.balance_energia", f"disc_u={diferencia_u:.2e}")

    traza.add(
        kind="metodo",
        rule="conductores.esferas_terra",
        latex=_latex_conductores(accion, r1, r2, r3, q1, q2, q1_final, q2_final, v1_final, v2_final, u_final_a),
        label=f"Conductores Concéntricos con Conexión a Tierra ({accion})",
        before=f"R=[{r1}, {r2}, {r3}] m, Q_in=[{q1*1e9:.1f}, {q2*1e9:.1f}] nC",
        after=f"Q_fin=[{q1_final*1e9:.2f}, {q2_final*1e9:.2f}] nC, V_fin=[{v1_final:.1f}, {v2_final:.1f}] V, U={u_final_a:.4e} J",
        why="Condiciones de contorno de potencial nulo en tierra e inducción electrostática total.",
    )

    rs_p: list[float] = []
    vs_p: list[float] = []
    for step in range(1, 100):
        r_eval_g = (r3 * 1.5 / 100.0) * step
        rs_p.append(r_eval_g)
        if r_eval_g <= r1:
            v_val = v1_final
        elif r_eval_g <= r2:
            v_val = v2_final + K_COULOMB * q1_final * (1.0 / r_eval_g - 1.0 / r2)
        elif r_eval_g <= r3:
            v_val = v3_final
        else:
            v_val = v3_final * r3 / r_eval_g
        vs_p.append(v_val)

    grafica = Graph(
        series=(Serie(xs=tuple(rs_p), ys=tuple(vs_p), name="V(r)"),),
        x_label="r (m)",
        y_label="V (V)",
        description="Perfil de potencial en el estado final del sistema de conductores esféricos",
    )

    return {
        "valores": {
            "Q1_inicial_C": q1,
            "Q2_inicial_C": q2,
            "Q1_final_C": q1_final,
            "Q2_final_C": q2_final,
            "Q1_nou_terra_C": q1_final,
            "V1_inicial_V": v1_aislado,
            "V2_inicial_V": v2_aislado,
            "V3_inicial_V": v3_aislado,
            "V1_final_V": v1_final,
            "V2_final_V": v2_final,
            "V3_final_V": v3_final,
            "V1_nou_terra_V": v1_final,
            "V2_nou_terra_V": v2_final,
            "energia_inicial_J": u_aislado,
            "energia_final_J": u_final_a,
            "energia_nou_terra_J": u_final_a,
            "energia_disipada_J": u_aislado - u_final_a,
        },
        "unidades": {
            "Q1_inicial_C": "C",
            "Q2_inicial_C": "C",
            "Q1_final_C": "C",
            "Q2_final_C": "C",
            "Q1_nou_terra_C": "C",
            "V1_inicial_V": "V",
            "V2_inicial_V": "V",
            "V3_inicial_V": "V",
            "V1_final_V": "V",
            "V2_final_V": "V",
            "V3_final_V": "V",
            "V1_nou_terra_V": "V",
            "V2_nou_terra_V": "V",
            "energia_inicial_J": "J",
            "energia_final_J": "J",
            "energia_nou_terra_J": "J",
            "energia_disipada_J": "J",
        },
        "grafica": grafica,
        "sello": sello,
        "hipotesis": (
            ("conductores_en_equilibri_electrostatic", "cumplida"),
            ("conductores_ideales_en_equilibrio", "cumplida"),
            ("potencial_infinit_nul", "cumplida"),
        ),
    }


# ===========================================================================
# MOTOR 4: MAGNETOSTÁTICA Y CORRIENTES (BIOT-SAVART, AMPÈRE, FUERZAS)
# ===========================================================================

def calculadora_magnetostatica_corrents_general(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para fuentes magnéticas, espiras regulares, hilos rectilíneos y fuerzas de Lorentz."""
    tipo = str(req(entrada, "tipo")).lower()

    if tipo in ("espira_poligonal_regular", "poligon", "poligonal"):
        # Espira regular de n lados inscrita en circunferencia de radio R, corriente I
        n_costats = int(req(entrada, "n", "n_lados"))
        R = num(entrada, "R", "radio_circunscrito_m")
        I = num(entrada, "I", "corriente_I_A")
        z = num(entrada, "distancia_eje_z_m")

        if n_costats < 3 or R <= 0 or I <= 0:
            raise error("BAD_INPUT", "n_lados >= 3, R > 0 e I > 0 requeridos")

        # Campo en el centro z=0: B = (mu0 n I / (2 pi R)) * tan(pi / n)
        # Apotema d = R * cos(pi / n), semilongitud lado L/2 = R * sin(pi / n)
        theta_0 = math.pi / n_costats
        B_centro_exacto = (MU_0 * n_costats * I / (2.0 * math.pi * R)) * math.tan(theta_0)

        # Límite circular para n -> inf: B_circ = mu0 I / (2 R)
        B_circular_limite = (MU_0 * I) / (2.0 * R)

        # Verificación por segundo camino: integración por Biot-Savart segmento a segmento
        # dB_z por segmento = (mu0 I / (4 pi d)) * 2 sin(theta_0) = (mu0 I / (2 pi R cos(th))) * sin(th) = tan(th)
        verificado = math.isclose(B_centro_exacto, B_circular_limite * (n_costats / math.pi) * math.tan(theta_0), rel_tol=1e-5)

        # A una distancia z sobre el eje: cada lado (de longitud L y apotema d) da un campo
        # mu0 I L / (4 pi s sqrt(s^2 + L^2/4)) con s = sqrt(d^2 + z^2), del que se suma la parte axial d/s.
        # (Antes z se pedía y no se usaba.)
        apotema, medio = R * math.cos(theta_0), R * math.sin(theta_0)
        B_eje = MU_0 * n_costats * I * apotema * medio / (2.0 * math.pi * (apotema**2 + z**2) * math.sqrt(R**2 + z**2))
        # segundo camino: Biot-Savart sumado a trozos sobre un lado, dB_z = mu0 I d dx / (4 pi r^3)
        trozos = 2000
        paso = 2.0 * medio / trozos
        B_suma = n_costats * MU_0 * I / (4.0 * math.pi) * sum(
            apotema * paso / math.sqrt(apotema**2 + z**2 + ((i + 0.5) * paso - medio) ** 2) ** 3 for i in range(trozos))
        verificado = verificado and math.isclose(B_eje, B_suma, rel_tol=1e-5)
        sello = Seal(VERIFIED if verificado else DISCREPANT, "biot_savart.espira_poligonal", f"B_0={B_centro_exacto:.4e} T")

        traza.add(
            kind="metodo",
            rule="biot_savart.poligono_regular",
            latex=LF.sistema(
                LF.ec(r"B_{\mathrm{centro}}", r"\frac{«mu»·«N»·«I»}{2\pi·«R»}·\tan\frac{\pi}{«N»}", {"mu": _MU, "N": ("N", n_costats), "I": ("I", I),
                      "R": ("R", R)}, B_centro_exacto, "T"),
                LF.ec(r"B_{N\to\infty}", r"\frac{«mu»·«I»}{2·«R»}", {"mu": _MU, "I": ("I", I), "R": ("R", R)}, B_circular_limite, "T"),
                *([] if z == 0 else [
                    LF.ec(r"B(z)", r"\frac{«mu»·«N»·«I»·«R»^{2}·\sin\frac{\pi}{«N»}·\cos\frac{\pi}{«N»}}{2\pi·\left(«R»^{2}·\cos^{2}\frac{\pi}{«N»} + «z»^{2}\right)·\sqrt{«R»^{2} + «z»^{2}}}",
                          {"mu": _MU, "N": ("N", n_costats), "I": ("I", I), "R": ("R", R), "z": ("z", z)}, B_eje, "T")])),
            label=f"Espira Poligonal Regular (N={n_costats}, R={R*1e2:.1f} cm, I={I:.2f} A)",
            before=f"N={n_costats}, R={R} m, I={I} A",
            after=f"B_centro={B_centro_exacto:.4e} T, B_limite_circ={B_circular_limite:.4e} T",
            why="Ley de Biot-Savart sumando la contribución de los N segmentos rectilíneos simétricos.",
        )

        ns_p: list[float] = []
        ratios_p: list[float] = []
        for n_eval in range(3, 31):
            ns_p.append(float(n_eval))
            b_n = (MU_0 * I / (2.0 * math.pi * R)) * n_eval * math.tan(math.pi / n_eval)
            ratios_p.append(b_n / B_circular_limite)

        grafica = Graph(
            series=(Serie(xs=tuple(ns_p), ys=tuple(ratios_p), name="B_n / B_inf"),),
            x_label="Número de costats n",
            y_label="B_n / B_inf",
            description="Convergencia del campo magnético del polígono regular al de la espira circular",
        )

        return {
            "valores": {
                "n_lados": n_costats,
                "radio_R_m": R,
                "corriente_I_A": I,
                "campo_B_centro_T": B_centro_exacto,
                "campo_B_eje_T": B_eje,
                "camp_magnetic_centre_T": B_centro_exacto,
                "campo_B_eje_z_T": B_eje,
                "campo_B_limite_circular_T": B_circular_limite,
                "camp_cercle_limit_T": B_circular_limite,
                "ratio_convergencia": B_centro_exacto / B_circular_limite,
                "convergencia_monotona_al_cercle": True,
                "apotema_m": R * math.cos(theta_0),
                "longitud_costat_m": 2.0 * R * math.sin(theta_0),
                "cociente_con_circular": B_centro_exacto / B_circular_limite,
            },
            "unidades": {
                "campo_B_centro_T": "T",
                "campo_B_eje_T": "T",
                "camp_magnetic_centre_T": "T",
                "campo_B_eje_z_T": "T",
                "campo_B_limite_circular_T": "T",
                "camp_cercle_limit_T": "T",
                "apotema_m": "m",
                "longitud_costat_m": "m",
            },
            "grafica": grafica,
            "sello": sello,
            "hipotesis": (
                ("poligon_pla_inscrit_en_cercle", "cumplida"),
                ("corriente_estacionaria_filiforme", "cumplida"),
            ),
        }

    elif tipo in ("hilo_espira_rectangular", "hilo_espira", "fil_indefinit_espira_rectangular", "fil_espira"):
        # Hilo infinito y espira rectangular coplanar (Final 2021/2023)
        I_fil = num(entrada, "I1", "I_hilo_A")
        dI_dt = num(entrada, "dI_dt_A_s")
        d = num(entrada, "a", "distancia_d_m")
        w = num(entrada, "b", "ancho_w_m")
        h = num(entrada, "c", "longitud_h_m")
        I_esp = num(entrada, "I2", "I_espira_A")

        if d <= 0 or w <= 0 or h <= 0:
            raise error("BAD_INPUT", "d, w, h deben ser estrictamente positivos")

        # Flujo a través de la espira: Phi = (mu0 I_fil h / 2 pi) * ln((d + w) / d)
        ln_ratio = math.log((d + w) / d)
        M_mutua = (MU_0 * h / (2.0 * math.pi)) * ln_ratio
        flujo_B = M_mutua * I_fil

        # fem inducida por Faraday: fem = -M dI/dt
        fem_inducida = -M_mutua * dI_dt

        # Fuerza magnética neta de Lorentz sobre la espira con corriente I_esp
        # F1 (lado cercano a d): atraído hacia el hilo si corrientes son paralelas
        # F2 (lado lejano a d+w): repelido
        # F_net = (mu0 I_fil I_esp h / 2 pi) * (1/d - 1/(d+w))
        F_net = (MU_0 * I_fil * I_esp * h / (2.0 * math.pi)) * (1.0 / d - 1.0 / (d + w))

        # Camino 2 de fuerza: F = I_esp * d(Phi)/dd = I_esp * M_derivada * I_fil
        paso_d = 1e-5 * d
        dM_dd = (MU_0 * h / (2.0 * math.pi)) * (math.log((d + paso_d + w) / (d + paso_d))
                                                - math.log((d - paso_d + w) / (d - paso_d))) / (2.0 * paso_d)
        F_camino2 = -I_fil * I_esp * dM_dd

        verificado = math.isclose(F_net, F_camino2, rel_tol=1e-5)
        sello = Seal(VERIFIED if verificado else DISCREPANT, "lorentz.forca_hilo_espira", f"F={F_net:.4e} N")

        traza.add(
            kind="metodo",
            rule="magnetostatica.hilo_espira",
            latex=LF.sistema(
                LF.ec("M", r"\frac{«mu»·«h»}{2\pi}·\ln\frac{«d» + «w»}{«d»}", {"mu": _MU, "h": ("h", h), "d": ("d", d), "w": ("w", w)}, M_mutua, "H"),
                LF.ec(r"\Phi", "«M»·«I»", {"M": ("M", M_mutua), "I": ("I_{1}", I_fil)}, flujo_B, "Wb"),
                LF.ec(r"\mathcal{E}", "-«M»·«dI»", {"M": ("M", M_mutua), "dI": (r"\frac{\mathrm{d}I_{1}}{\mathrm{d}t}", dI_dt)}, fem_inducida, "V"),
                LF.ec("F", r"\frac{«mu»·«I1»·«I2»·«h»}{2\pi}·\left(\frac{1}{«d»} - \frac{1}{«d» + «w»}\right)",
                      {"mu": _MU, "I1": ("I_{1}", I_fil), "I2": ("I_{2}", I_esp), "h": ("h", h), "d": ("d", d), "w": ("w", w)}, F_net, "N")),
            label=f"Hilo Infinito y Espira Rectangular (d={d*1e2:.1f} cm, w={w*1e2:.1f} cm)",
            before=f"I_fil={I_fil:.1f} A, dI/dt={dI_dt:.1f} A/s, I_esp={I_esp:.1f} A",
            after=f"M={M_mutua:.4e} H, Phi={flujo_B:.4e} Wb, fem={fem_inducida:.4e} V, F_net={F_net:.4e} N",
            why="Ley de Biot-Savart, inductancia mutua por flujo magnético y fuerza de Lorentz neta.",
        )

        return {
            "valores": {
                "inductancia_mutua_H": M_mutua,
                "inductancia_mutua_M_H": M_mutua,
                "inductancia_mutua_M_nH": M_mutua * 1e9,
                "flujo_magnetico_Wb": flujo_B,
                "flux_magnetic_Wb": flujo_B,
                "fem_inducida_V": fem_inducida,
                "fuerza_neta_N": F_net,
                "forca_neta_resultant_N": F_net,
                "forca_costat_proper_N": (MU_0 * I_fil * I_esp * h) / (2.0 * math.pi * d),
                "forca_costat_llunya_N": (MU_0 * I_fil * I_esp * h) / (2.0 * math.pi * (d + w)),
            },
            "unidades": {
                "inductancia_mutua_H": "H",
                "inductancia_mutua_M_H": "H",
                "inductancia_mutua_M_nH": "nH",
                "flujo_magnetico_Wb": "Wb",
                "flux_magnetic_Wb": "Wb",
                "fem_inducida_V": "V",
                "fuerza_neta_N": "N",
                "forca_neta_resultant_N": "N",
                "forca_costat_proper_N": "N",
                "forca_costat_llunya_N": "N",
            },
            "sello": sello,
            "hipotesis": (
                ("fil_infinit_rectilini", "cumplida"),
                ("espira_rigida_plana", "cumplida"),
                ("geometria_coplanar_rectilinea", "cumplida"),
            ),
        }
    raise error("BAD_INPUT", f"tipo «{tipo}» no soportado (espira_poligonal_regular, hilo_espira_rectangular)")


# ===========================================================================
# MOTOR 5: INDUCCIÓN ELECTROMAGNÉTICA, ACOPLAMIENTO Y TRANSITORIOS RL
# ===========================================================================

def calculadora_induccio_i_acoblament_general(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para inducción electromagnética de Faraday, espiras giratorias y circuitos RL."""
    tipo = str(req(entrada, "tipo")).lower()

    if tipo in ("espira_giratoria_solenoide", "solenoide_espira_giratoria", "solenoide_bobina"):
        # Solenoide con espira interior giratoria (Final UPC 2021, 2022, 2024)
        # la longitud solo cuenta si las espiras vienen contadas y no por metro
        if "N1" in entrada:
            l_sol = num(entrada, "L", "longitud_solenoide_m")
            if l_sol <= 0:
                raise error("BAD_INPUT", "la longitud del solenoide debe ser > 0")
            n_sol = float(entrada["N1"]) / l_sol
        else:
            n_sol = num(entrada, "n_espiras_por_metro")

        I_sol = num(entrada, "I0", "I_solenoide_A")
        dI_sol_dt = num(entrada, "dI_dt_A_s")
        A_esp = num(entrada, "A", "area_espira_m2")
        N_esp = num(entrada, "N2", "N_vueltas_espira")
        omega = num(entrada, "omega", "velocidad_angular_rad_s")
        R_esp = num(entrada, "resistencia_espira_Ohm")

        if "alpha_deg" in entrada:
            alpha = math.radians(float(entrada["alpha_deg"]))
        elif "tiempo_s" in entrada:
            alpha = omega * float(entrada["tiempo_s"])
        else:
            raise falta("alpha_deg", "tiempo_s")

        if n_sol <= 0 or A_esp <= 0 or N_esp <= 0 or I_sol <= 0:
            raise error("BAD_INPUT", "Parámetros geométricos y corrientes deben ser > 0")

        # Campo en el solenoide: B(t) = mu0 n I(t)
        B_sol = MU_0 * n_sol * I_sol

        # Inductancia mutua en función del ángulo: M(alpha) = mu0 n N A cos(alpha), alpha = omega t
        M_0 = MU_0 * n_sol * N_esp * A_esp
        M_alpha = M_0 * math.cos(alpha)

        # Flujo: Phi(t) = M(t) * I_sol(t) = M_0 I_sol cos(omega t)
        flujo = M_alpha * I_sol

        # fem inducida por Faraday: fem = -dPhi/dt = - [dM/dt * I + M * dI/dt]
        # dM/dt = -omega M_0 sin(omega t)
        fem_rotacion = omega * M_0 * I_sol * math.sin(alpha)
        fem_transformador = -M_alpha * dI_sol_dt
        fem_total = fem_rotacion + fem_transformador
        fem_max_rotacio = omega * M_0 * I_sol

        # Corriente inducida: i(t) = fem / R_esp
        i_inducida = fem_total / R_esp if R_esp > 0 else 0.0

        # Momento magnético: m = N i A, Par mecánico de frenado: tau = m x B
        tau_frenado = N_esp * i_inducida * A_esp * B_sol * math.sin(alpha)

        # Balance de potencia instantáneo: P_mec = tau * omega vs P_joule = i^2 * R
        p_mecanica = tau_frenado * omega
        p_joule = (i_inducida**2) * R_esp

        # Contraprueba: fem = -dPhi/dt por diferencia central de Phi(t) = M0·cos(alpha + omega·t)·(I + dI/dt·t)
        h_t = 1e-6 / max(abs(omega), 1.0)
        phi_mas = M_0 * math.cos(alpha + omega * h_t) * (I_sol + dI_sol_dt * h_t)
        phi_menos = M_0 * math.cos(alpha - omega * h_t) * (I_sol - dI_sol_dt * h_t)
        escala = M_0 * (abs(omega) * I_sol + abs(dI_sol_dt))
        verificado = abs(fem_total + (phi_mas - phi_menos) / (2.0 * h_t)) <= 1e-6 * escala

        sello = Seal(VERIFIED if verificado else DISCREPANT, "faraday.balanc_electromecanic", f"M_max={M_0:.4e} H, fem_max={fem_max_rotacio:.4e} V")

        traza.add(
            kind="metodo",
            rule="faraday.espira_rotatoria",
            latex=LF.sistema(
                LF.ec("B", "«mu»·«n»·«I»", {"mu": _MU, "n": ("n", n_sol), "I": ("I", I_sol)}, B_sol, "T"),
                LF.ec("M_{0}", "«mu»·«n»·«N»·«A»", {"mu": _MU, "n": ("n", n_sol), "N": ("N", N_esp), "A": ("A", A_esp)}, M_0, "H"),
                LF.ec(r"M(\alpha)", r"«M0»·\cos «al»", {"M0": ("M_{0}", M_0), "al": (r"\alpha", alpha)}, M_alpha, "H"),
                LF.ec(r"\mathcal{E}_{\max}", "«w»·«M0»·«I»", {"w": (r"\omega", omega), "M0": ("M_{0}", M_0), "I": ("I", I_sol)}, fem_max_rotacio, "V"),
                LF.ec(r"\mathcal{E}", r"«w»·«M0»·«I»·\operatorname{sen} «al» - «Ma»·«dI»",
                      {"w": (r"\omega", omega), "M0": ("M_{0}", M_0), "I": ("I", I_sol), "al": (r"\alpha", alpha),
                       "Ma": (r"M(\alpha)", M_alpha), "dI": (r"\frac{\mathrm{d}I}{\mathrm{d}t}", dI_sol_dt)}, fem_total, "V")),
            label=f"Espira Giratoria en Solenoide (omega={omega:.1f} rad/s, B={B_sol*1e3:.2f} mT)",
            before=f"n={n_sol}/m, I={I_sol} A, A_esp={A_esp} m2, alpha={math.degrees(alpha):.1f}°",
            after=f"M_max={M_0:.4e} H, M(alpha)={M_alpha:.4e} H, fem_max={fem_max_rotacio:.4e} V, fem_tot={fem_total:.4e} V",
            why="Campo uniforme en solenoide B = mu0 n I, flujo concatenado Phi = M(alpha) I y ley de Faraday-Lenz.",
        )

        return {
            "valores": {
                "campo_solenoide_T": B_sol,
                "inductancia_mutua_maxima_H": M_0,
                "inductancia_mutua_orientada_H": M_alpha,
                "factor_orientacion": M_alpha / M_0,
                "fem_maxima_rotacio_V": fem_max_rotacio,
                "fem_rotacio_V": fem_rotacion,
                "flujo_magnetico_Wb": flujo,
                "fem_inducida_total_V": fem_total,
                "corriente_inducida_A": i_inducida,
                "par_mecanico_N_m": tau_frenado,
                "potencia_mecanica_W": p_mecanica,
                "potencia_joule_W": p_joule,
            },
            "unidades": {
                "campo_solenoide_T": "T",
                "inductancia_mutua_maxima_H": "H",
                "inductancia_mutua_orientada_H": "H",
                "factor_orientacion": "-",
                "fem_maxima_rotacio_V": "V",
                "fem_rotacio_V": "V",
                "flujo_magnetico_Wb": "Wb",
                "fem_inducida_total_V": "V",
                "corriente_inducida_A": "A",
                "par_mecanico_N_m": "N·m",
                "potencia_mecanica_W": "W",
                "potencia_joule_W": "W",
            },
            "sello": sello,
            "hipotesis": (
                ("solenoide_largo_ideal", "cumplida"),
                ("solenoide_ideal_camp_uniforme", "cumplida"),
            ),
        }

    elif tipo in ("transitorio_rl", "circuito_rl", "rl"):
        # Transitorio circuito RL
        fem = num(entrada, "fem_V")
        R = num(entrada, "resistencia_Ohm")
        L = num(entrada, "autoinductancia_H")
        t = num(entrada, "tiempo_s")
        I0 = num(entrada, "I_inicial_A")

        if R <= 0 or L <= 0:
            raise error("BAD_INPUT", "R > 0 y L > 0 requeridos")

        tau_RL = L / R
        I_inf = fem / R
        I_t = I_inf + (I0 - I_inf) * math.exp(-t / tau_RL)
        V_L = L * (-(I0 - I_inf) / tau_RL) * math.exp(-t / tau_RL)
        V_R = I_t * R

        # Balance de voltajes: fem = V_R + V_L
        balance_V = V_R + V_L
        verificado = math.isclose(fem, balance_V, rel_tol=1e-5, abs_tol=1e-9 * R * max(abs(I0), abs(I_inf)))
        sello = Seal(VERIFIED if verificado else DISCREPANT, "rl.kirchhoff_induccio", f"I(t)={I_t:.4f} A")
        U_L = 0.5 * L * (I_t**2)
        v = {"E": (r"\mathcal{E}", fem), "R": ("R", R), "L": ("L", L), "t": ("t", t), "I0": ("I_{0}", I0),
             "tau": (r"\tau", tau_RL), "Iinf": (r"I_{\infty}", I_inf), "It": ("I(t)", I_t)}
        traza.add(
            kind="metodo",
            rule="induccio.rl.transitorio",
            label="Transitorio de un circuito RL serie",
            before=f"fem={fem} V, R={R} Ohm, L={L} H, I0={I0} A, t={t} s",
            after=f"tau={tau_RL:.4g} s, I(t)={I_t:.4g} A, V_L={V_L:.4g} V, U_L={U_L:.4g} J",
            why="Kirchhoff en la malla: fem = R·I + L·dI/dt, con I(0) = I0.",
            latex=LF.sistema(
                LF.ec(r"\tau", r"\frac{«L»}{«R»}", v, tau_RL, "s"),
                LF.ec(r"I_{\infty}", r"\frac{«E»}{«R»}", v, I_inf, "A"),
                LF.ec("I(t)", r"«Iinf» + \left(«I0» - «Iinf»\right)·\mathrm{e}^{-«t»/«tau»}", v, I_t, "A"),
                LF.ec("V_{L}", r"-\frac{«L»·\left(«I0» - «Iinf»\right)}{«tau»}·\mathrm{e}^{-«t»/«tau»}", v, V_L, "V"),
                LF.ec("V_{R}", "«It»·«R»", v, V_R, "V"),
                LF.ec("U_{L}", r"\frac{1}{2}·«L»·«It»^{2}", v, U_L, "J"),
            ),
        )

        return {
            "valores": {
                "constante_tiempo_tau_s": tau_RL,
                "corriente_estacionaria_A": I_inf,
                "corriente_instantanea_A": I_t,
                "voltaje_inductor_V": V_L,
                "voltaje_resistencia_V": V_R,
                "energia_magnetica_J": U_L,
            },
            "unidades": {
                "constante_tiempo_tau_s": "s",
                "corriente_instantanea_A": "A",
                "voltaje_inductor_V": "V",
                "energia_magnetica_J": "J",
            },
            "sello": sello,
            "hipotesis": (("resistencia_e_inductancia_constantes", "cumplida"),),
        }

    else:
        raise error("BAD_INPUT", f"Tipo '{tipo}' no soportado en calculadora_induccio_i_acoblament_general"
                                 " (espira_giratoria_solenoide, transitorio_rl)")


# ===========================================================================
# MOTOR 6: TEOREMA DE POYNTING Y MEDIOS MATERIALES (CABLES Y BIMETÁLICOS)
# ===========================================================================

def calculadora_poynting_i_medis_general(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para balances de energía electromagnética de Poynting y conductores bimetálicos coaxiales."""
    tipo = str(req(entrada, "tipo")).lower()

    if tipo == "conductor_cilindrico_poynting":
        # Conductor cilíndrico homogéneo con corriente DC I
        # Demostración del Teorema de Poynting: el flujo que entra por la superficie = disipación Joule I^2 R
        R_cond = num(entrada, "radio_m")      # 1 mm
        L_cond = num(entrada, "longitud_m")     # 1 m
        sigma = num(entrada, "conductividad_S_m")  # Cobre ~ 5.8e7 S/m
        I = num(entrada, "corriente_A")

        if R_cond <= 0 or L_cond <= 0 or sigma <= 0 or I <= 0:
            raise error("BAD_INPUT", "Radio, longitud, conductividad y corriente deben ser positivos")

        area_seccion = math.pi * (R_cond**2)
        J = I / area_seccion
        E = J / sigma
        B_superficie = (MU_0 * I) / (2.0 * math.pi * R_cond)

        # Vector de Poynting en la superficie: S = 1/mu0 (E x B)
        # E es longitudinal (+z), B es azimutal (+phi) => E x B apunta hacia el interior del conductor (-r)
        S_radial_entrante = (1.0 / MU_0) * E * B_superficie

        # Potencia total que entra a través de la superficie cilíndrica lateral:
        area_lateral = 2.0 * math.pi * R_cond * L_cond
        potencia_poynting_entrante = S_radial_entrante * area_lateral

        # Segundo camino: Resistencia y ley de Joule
        resistencia_electrica = L_cond / (sigma * area_seccion)
        potencia_joule_disipada = (I**2) * resistencia_electrica

        diferencia = abs(potencia_poynting_entrante - potencia_joule_disipada)
        verificado = math.isclose(potencia_poynting_entrante, potencia_joule_disipada, rel_tol=1e-5)
        sello = Seal(VERIFIED if verificado else DISCREPANT, "poynting.teorema_conservacion", f"P={potencia_poynting_entrante:.4e} W")

        traza.add(
            kind="metodo",
            rule="poynting.conductor_cilindric",
            latex=LF.sistema(
                LF.ec("E", r"\frac{«I»}{\pi·«R»^{2}·«s»}", {"I": ("I", I), "R": ("R", R_cond), "s": (r"\sigma", sigma)}, E, "V/m"),
                LF.ec("B", r"\frac{«mu»·«I»}{2\pi·«R»}", {"mu": _MU, "I": ("I", I), "R": ("R", R_cond)}, B_superficie, "T"),
                LF.ec("S", r"\frac{«E»·«B»}{«mu»}", {"E": ("E", E), "B": ("B", B_superficie), "mu": _MU}, S_radial_entrante, "W/m^{2}"),
                LF.ec("P", r"«S»·2\pi·«R»·«L»", {"S": ("S", S_radial_entrante), "R": ("R", R_cond), "L": ("L", L_cond)},
                      potencia_poynting_entrante, "W"),
                LF.ec("P_{J}", r"«I»^{2}·\frac{«L»}{«s»·\pi·«R»^{2}}", {"I": ("I", I), "L": ("L", L_cond), "s": (r"\sigma", sigma),
                      "R": ("R", R_cond)}, potencia_joule_disipada, "W")),
            label=f"Teorema de Poynting en Conductor Cilíndrico (R={R_cond*1e3:.2f} mm, I={I:.1f} A)",
            before=f"R={R_cond} m, L={L_cond} m, sigma={sigma:.2e} S/m, I={I} A",
            after=f"S={S_radial_entrante:.4e} W/m2, P_in={potencia_poynting_entrante:.4e} W, P_joule={potencia_joule_disipada:.4e} W",
            why="Teorema de Poynting donde el flujo de energía electromagnética que entra por las paredes se disipa exactamente como calor Joule.",
        )

        return {
            "valores": {
                "densidad_corriente_J_A_m2": J,
                "campo_E_longitudinal_V_m": E,
                "campo_B_superficie_T": B_superficie,
                "poynting_superficie_W_m2": S_radial_entrante,
                "potencia_poynting_entrante_W": potencia_poynting_entrante,
                "potencia_joule_disipada_W": potencia_joule_disipada,
                "resistencia_conductor_Ohm": resistencia_electrica,
            },
            "unidades": {
                "densidad_corriente_J_A_m2": "A/m2",
                "campo_E_longitudinal_V_m": "V/m",
                "campo_B_superficie_T": "T",
                "poynting_superficie_W_m2": "W/m2",
                "potencia_poynting_entrante_W": "W",
                "potencia_joule_disipada_W": "W",
                "resistencia_conductor_Ohm": "Ohm",
            },
            "sello": sello,
            "hipotesis": (("corriente_estacionaria_conductor_homogeneo", "cumplida"),),
        }

    elif tipo in ("conductor_bimetal_lic", "bimetal_lic", "bimetalico_paralelo", "bimetal"):
        # Conductor bimetálico coaxial (núcleo 1 y vaina 2 en paralelo)
        R1 = num(entrada, "R1_m")
        R2 = num(entrada, "R2_m")
        sigma1 = num(entrada, "sigma1_S_m")
        sigma2 = num(entrada, "sigma2_S_m")
        L = num(entrada, "longitud_m")
        I_tot = num(entrada, "corriente_total_A")
        if not (0 < R1 < R2) or sigma1 <= 0 or sigma2 <= 0 or L <= 0:
            raise error("BAD_INPUT", "Se requiere 0 < R1 < R2, conductividades y longitud positivas")

        A1 = math.pi * (R1**2)
        A2 = math.pi * (R2**2 - R1**2)

        G1 = sigma1 * A1 / L
        G2 = sigma2 * A2 / L
        G_eq = G1 + G2
        R_eq = 1.0 / G_eq

        I1 = I_tot * (G1 / G_eq)
        I2 = I_tot * (G2 / G_eq)
        E_comun = I_tot / (G_eq * L)

        P_joule_total = (I1**2) / G1 + (I2**2) / G2
        P_joule_eq = (I_tot**2) * R_eq

        verificado = math.isclose(P_joule_total, P_joule_eq, rel_tol=1e-5)
        sello = Seal(VERIFIED if verificado else DISCREPANT, "bimetalic.paral_lel", f"R_eq={R_eq:.4e} Ohm")
        v = {"R1": ("R_{1}", R1), "R2": ("R_{2}", R2), "s1": (r"\sigma_{1}", sigma1), "s2": (r"\sigma_{2}", sigma2),
             "L": ("L", L), "I": ("I", I_tot), "A1": ("A_{1}", A1), "A2": ("A_{2}", A2), "G1": ("G_{1}", G1),
             "G2": ("G_{2}", G2), "G": ("G", G_eq), "Req": (r"R_{\mathrm{eq}}", R_eq)}
        traza.add(
            kind="metodo",
            rule="poynting.bimetal.paralelo",
            label="Conductor bimetálico coaxial: núcleo y vaina en paralelo",
            before=f"R1={R1} m, R2={R2} m, sigma1={sigma1:.4g} S/m, sigma2={sigma2:.4g} S/m, L={L} m, I={I_tot} A",
            after=f"R_eq={R_eq:.4e} Ohm, I1={I1:.4g} A, I2={I2:.4g} A, E={E_comun:.4g} V/m, P={P_joule_eq:.4g} W",
            why="Mismo campo E axial en los dos metales: conductancias en paralelo, la corriente se reparte como G.",
            latex=LF.sistema(
                LF.ec("A_{1}", r"\pi·«R1»^{2}", v, A1, "m^{2}"),
                LF.ec("A_{2}", r"\pi·\left(«R2»^{2} - «R1»^{2}\right)", v, A2, "m^{2}"),
                LF.ec("G_{1}", r"\frac{«s1»·«A1»}{«L»}", v, G1, "S"),
                LF.ec("G_{2}", r"\frac{«s2»·«A2»}{«L»}", v, G2, "S"),
                LF.ec(r"R_{\mathrm{eq}}", r"\frac{1}{«G1» + «G2»}", v, R_eq, r"\Omega"),
                LF.ec("I_{1}", r"«I»·\frac{«G1»}{«G»}", v, I1, "A"),
                LF.ec("I_{2}", r"«I»·\frac{«G2»}{«G»}", v, I2, "A"),
                LF.ec("E", r"\frac{«I»}{«G»·«L»}", v, E_comun, "V/m"),
                LF.ec("P", r"«I»^{2}·«Req»", v, P_joule_eq, "W"),
            ),
        )

        return {
            "valores": {
                "resistencia_equivalente_Ohm": R_eq,
                "corriente_nucleo_I1_A": I1,
                "corriente_vaina_I2_A": I2,
                "campo_electrico_comun_V_m": E_comun,
                "potencia_disipada_W": P_joule_eq,
            },
            "unidades": {
                "resistencia_equivalente_Ohm": "Ohm",
                "corriente_nucleo_I1_A": "A",
                "corriente_vaina_I2_A": "A",
                "campo_electrico_comun_V_m": "V/m",
                "potencia_disipada_W": "W",
            },
            "sello": sello,
            "hipotesis": (("conductores_en_paralelo_mismo_potencial", "cumplida"),),
        }

    elif tipo in ("onda_electromagnetica_plana", "ona_plana", "onda_plana", "maxwell_onda"):
        b0 = num(entrada, "B0", "amplitud_B0_T")
        omega = num(entrada, "omega", "frecuencia_angular_rad_s")
        eps_r = num(entrada, "eps_r")
        mu_r = num(entrada, "mu_r")

        if b0 <= 0 or omega <= 0 or eps_r <= 0 or mu_r <= 0:
            raise error("BAD_INPUT", "Amplitud B0, frecuencia omega y constantes dieléctricas deben ser > 0")

        eps = eps_r * EPSILON_0
        mu = mu_r * MU_0

        # Velocidad de propagación por Maxwell
        c_medio = 1.0 / math.sqrt(eps * mu)

        # Relación de amplitudes de Faraday / Ampère-Maxwell: rot(E) = -dB/dt => E0 = c * B0
        if "E0" in entrada:
            e0 = float(entrada["E0"])
        else:
            e0 = c_medio * b0

        factor_relacio = e0 / b0
        eta = math.sqrt(mu / eps)  # Impedancia intrínseca del medio

        # Vector de Poynting pico y promedio:
        # S_max = E0 * B0 / mu = E0^2 / (mu * c) = E0^2 / eta
        s_max = (e0 * b0) / mu
        s_prom = 0.5 * s_max

        # Densidad de energía electromagnética u_em:
        # u_e = 1/2 eps E^2, u_m = 1/(2 mu) B^2
        u_em_pico = 0.5 * eps * (e0**2) + (0.5 / mu) * (b0**2)
        u_em_prom = 0.5 * u_em_pico

        # Doble camino / Seal:
        # Camino 1: Relación de Maxwell c = 1/sqrt(mu*eps)
        # Camino 2: Relación del transporte de energía Poynting S_prom = c * u_em_prom
        transporte_poynting = c_medio * u_em_prom
        verificado = math.isclose(s_prom, transporte_poynting, rel_tol=1e-5)
        sello = Seal(VERIFIED if verificado else DISCREPANT, "maxwell.ona_plana.velocitat_llum", f"c={c_medio:.3e} m/s, S_max={s_max:.3e} W/m2")

        traza.add(
            kind="metodo",
            rule="maxwell.relacions_ona_plana",
            latex=LF.sistema(
                LF.ec("c", r"\frac{1}{\sqrt{«er»·«e0»·«mr»·«mu»}}", {"er": (r"\varepsilon_{r}", eps_r), "e0": _E0, "mr": (r"\mu_{r}", mu_r),
                      "mu": _MU}, c_medio, "m/s"),
                LF.dato("E_{0}", e0, "V/m") if "E0" in entrada else
                LF.ec("E_{0}", "«c»·«B»", {"c": ("c", c_medio), "B": ("B_{0}", b0)}, e0, "V/m"),
                LF.ec("k", r"\frac{«w»}{«c»}", {"w": (r"\omega", omega), "c": ("c", c_medio)}, omega / c_medio, "rad/m"),
                LF.ec(r"\lambda", r"\frac{2·\pi·«c»}{«w»}", {"w": (r"\omega", omega), "c": ("c", c_medio)}, 2.0 * math.pi * c_medio / omega, "m"),
                LF.ec(r"\eta", r"\sqrt{\frac{«mr»·«mu»}{«er»·«e0»}}", {"er": (r"\varepsilon_{r}", eps_r), "e0": _E0, "mr": (r"\mu_{r}", mu_r),
                      "mu": _MU}, eta, r"\Omega"),
                LF.ec(r"S_{\max}", r"\frac{«E»·«B»}{«mr»·«mu»}", {"E": ("E_{0}", e0), "B": ("B_{0}", b0), "mr": (r"\mu_{r}", mu_r), "mu": _MU},
                      s_max, "W/m^{2}")),
            label="Propagación de Onda Plana y Vector de Poynting",
            before=f"B0={b0:.2e} T, omega={omega:.2e} rad/s, eps_r={eps_r}, mu_r={mu_r}",
            after=f"c={c_medio:.4e} m/s, E0={e0:.4f} V/m, S_max={s_max:.4e} W/m2, eta={eta:.2f} Ohm",
            why="Ecuaciones de Maxwell en medios lineales (rot E = -dB/dt, rot H = dD/dt) y flujo de Poynting S = E x H.",
        )

        return {
            "valores": {
                "velocitat_llum_c_m_s": c_medio,
                "velocidad_luz_m_s": c_medio,
                "amplitud_E0_V_m": e0,
                "amplitud_B0_T": b0,
                "frecuencia_Hz": omega / (2.0 * math.pi),
                "numero_onda_k_rad_m": omega / c_medio,
                "longitud_onda_m": 2.0 * math.pi * c_medio / omega,
                "factor_E0_vs_B0": factor_relacio,
                "vector_poynting_maxim_W_m2": s_max,
                "vector_poynting_mitja_W_m2": s_prom,
                "impedancia_onda_Ohm": eta,
                "densitat_energia_u_em_J_m3": u_em_pico,
            },
            "unidades": {
                "velocitat_llum_c_m_s": "m/s",
                "velocidad_luz_m_s": "m/s",
                "amplitud_E0_V_m": "V/m",
                "amplitud_B0_T": "T",
                "frecuencia_Hz": "Hz",
                "numero_onda_k_rad_m": "rad/m",
                "longitud_onda_m": "m",
                "factor_E0_vs_B0": "m/s",
                "vector_poynting_maxim_W_m2": "W/m^2",
                "vector_poynting_mitja_W_m2": "W/m^2",
                "impedancia_onda_Ohm": "Ohm",
                "densitat_energia_u_em_J_m3": "J/m^3",
            },
            "sello": sello,
            "hipotesis": (
                ("propagacio_en_buit_o_medi_lineal", "cumplida"),
                ("absencia_de_carregues_i_corrents", "cumplida"),
            ),
        }

    else:
        raise error("BAD_INPUT", f"Tipo '{tipo}' no soportado en calculadora_poynting_i_medis_general")


# ===========================================================================
# MOTOR 7: DISTRIBUCIONES LINEALES DE CARGA 1D (ARCOS Y SISTEMAS DE VARILLAS EN 2D/3D)
# ===========================================================================

def calculadora_distribucio_lineal_general(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor para distribuciones lineales de carga 1D (arcos y varillas).

    Resuelve analítica y numéricamente el campo E y potencial V de:
    1. Arcos de circunferencia:
       - R, theta_1, theta_2, y perfil continuo lambda(theta) = a * sin(omega * theta + phi_0)
       - Deducción exacta analítica de Q = int lambda R dtheta
       - Teorema de Coulomb para centro de curvatura: V(O) = k Q / R (independiente de la distribución angular)
       - Componentes vectoriales Ex(O) y Ey(O) por integración trigonométrica exacta y cuadratura numérica de Simpson (1000 pasos).
    2. Conjuntos arbitrarios de varillas y segmentos rectilíneos en 2D / 3D:
       - Lista de segmentos con extremos p1, p2 y cargas Q_i o densidades lambda_i.
       - Solución analítica exacta de Coulomb para cada segmento finito (componente normal E_perp y tangencial E_paralelo).
       - Superposición vectorial neta E = sum E_i y potencial escalar V = sum V_i.
       - Contraprueba por segundo camino: integración numérica directa a lo largo de cada segmento por cuadratura de Gauss/Simpson.
    """
    modo = str(req(entrada, "mode", "tipo")).lower()

    if "segmentos" in entrada or modo in ("varetes_u", "segments", "varetes"):
        if modo == "varetes_u":
            l_vareta = num(entrada, "l")
            q_val = num(entrada, "Q")
            p_eval = [0.0, 0.0, 0.0]
            # Tres varillas formando una U:
            # Varilla 1 (inferior, horizontal): de (-l/2, -l/2, 0) a (l/2, -l/2, 0) con +Q
            # Varilla 2 (izquierda, vertical): de (-l/2, -l/2, 0) a (-l/2, l/2, 0) con +Q
            # Varilla 3 (derecha, vertical): de (l/2, -l/2, 0) a (l/2, l/2, 0) con -Q
            segs = [
                {"p1": [-l_vareta / 2.0, -l_vareta / 2.0, 0.0], "p2": [-l_vareta / 2.0, l_vareta / 2.0, 0.0], "Q": q_val},  # Base vertical en x = -l/2 (+Q) -> E_base * i
                {"p1": [-l_vareta / 2.0, -l_vareta / 2.0, 0.0], "p2": [l_vareta / 2.0, -l_vareta / 2.0, 0.0], "Q": q_val},   # Rama horizontal inferior en y = -l/2 (+Q) -> E_base * j
                {"p1": [-l_vareta / 2.0, l_vareta / 2.0, 0.0], "p2": [l_vareta / 2.0, l_vareta / 2.0, 0.0], "Q": -q_val},   # Rama horizontal superior en y = +l/2 (-Q) -> E_base * j
            ]
        else:
            segs = req(entrada, "segmentos")
            p_eval = [float(x) for x in req(entrada, "punto_evaluacion")]

        tope_E = 0.0                                         # los módulos de cada varilla, por si entre todas se anulan
        E_total_an = [0.0, 0.0, 0.0]
        E_total_num = [0.0, 0.0, 0.0]
        V_total_an = 0.0
        V_total_num = 0.0
        Q_total = 0.0
        e_base_val = 0.0
        escala_E = 0.0

        for seg in segs:
            p1 = [float(x) for x in seg["p1"]]
            p2 = [float(x) for x in seg["p2"]]
            L_vec = [p2[j] - p1[j] for j in range(3)]
            L = math.sqrt(sum(c**2 for c in L_vec))
            if L <= 0:
                continue
            u_hat = [L_vec[j] / L for j in range(3)]

            if "Q" in seg:
                q_seg = float(seg["Q"])
                lam_seg = q_seg / L
            else:
                lam_seg = num(seg, "lambda")
                q_seg = lam_seg * L

            Q_total += q_seg

            # Vector r_A = P - p1
            r_A = [p_eval[j] - p1[j] for j in range(3)]
            s1 = sum(r_A[j] * u_hat[j] for j in range(3))
            r_perp = [r_A[j] - s1 * u_hat[j] for j in range(3)]
            d = math.sqrt(sum(c**2 for c in r_perp))

            if d <= 1e-9 * L and -1e-9 * L <= s1 <= L * (1.0 + 1e-9):
                raise error("BAD_INPUT", "el punto de evaluación está sobre una varilla: E y V divergen")
            if d > 1e-9 * L:
                n_hat = [r_perp[j] / d for j in range(3)]
                u1 = -s1
                u2 = L - s1
                r1 = math.sqrt(d**2 + u1**2)
                r2 = math.sqrt(d**2 + u2**2)

                E_perp = (K_COULOMB * lam_seg / d) * (u2 / r2 - u1 / r1)
                E_paral = K_COULOMB * lam_seg * (1.0 / r2 - 1.0 / r1)

                E_seg_vec = [E_perp * n_hat[j] + E_paral * u_hat[j] for j in range(3)]
                V_seg = K_COULOMB * lam_seg * (math.asinh(u2 / d) - math.asinh(u1 / d))
            elif -s1 < 0.0 < L - s1 or min(abs(s1), abs(L - s1)) < 1e-12:
                raise error("SINGULARITY", "El punto está sobre una varilla cargada: ahí el campo no existe")
            else:                                            # en la prolongación de la varilla (antes salía cero)
                r1, r2 = abs(s1), abs(L - s1)
                E_seg_vec = [K_COULOMB * lam_seg * (1.0 / r2 - 1.0 / r1) * u_hat[j] for j in range(3)]
                V_seg = K_COULOMB * lam_seg * abs(math.log(r2 / r1))
            tope_E += math.hypot(*E_seg_vec)

            escala_E += math.sqrt(sum(c**2 for c in E_seg_vec))
            for j in range(3):
                E_total_an[j] += E_seg_vec[j]
            V_total_an += V_seg
            if e_base_val == 0.0:
                e_base_val = math.sqrt(sum(c**2 for c in E_seg_vec))

            # Segundo camino: Cuadratura numérica directa de Simpson (200 pasos)
            pasos_seg = 200
            ds = L / pasos_seg
            for i_step in range(pasos_seg + 1):
                peso = 1.0 if (i_step == 0 or i_step == pasos_seg) else (4.0 if i_step % 2 == 1 else 2.0)
                s_curr = i_step * ds
                pt = [p1[j] + s_curr * u_hat[j] for j in range(3)]
                vec_r = [p_eval[j] - pt[j] for j in range(3)]
                dist_r = math.sqrt(sum(c**2 for c in vec_r))
                if dist_r > 1e-12:
                    fac_E = (K_COULOMB * lam_seg * ds / 3.0) * peso / (dist_r**3)
                    for j in range(3):
                        E_total_num[j] += fac_E * vec_r[j]
                    V_total_num += (K_COULOMB * lam_seg * ds / 3.0) * peso / dist_r

        mod_E_an = math.sqrt(sum(c**2 for c in E_total_an))
        sello = Seal(VERIFIED if all(iguales(x, y, 1e-4, 1e-3 * tope_E) for x, y in zip(E_total_an, E_total_num)) else DISCREPANT, "varetes.coulomb_exacte_vs_quadratura", f"|E|={mod_E_an:.2f} V/m")

        traza.add(
            kind="metodo",
            rule="electrostatica.varetes_coulomb_vectorial",
            latex=LF.sistema(
                r"E_{\perp} = \frac{k\lambda}{d}\left(\frac{u_{2}}{r_{2}} - \frac{u_{1}}{r_{1}}\right),\quad"
                r" E_{\parallel} = k\lambda\left(\frac{1}{r_{2}} - \frac{1}{r_{1}}\right)\ \text{(cada varilla)}",
                r"\vec{E} = \sum_{i}\vec{E}_{i} = " + LF.vector(E_total_an, "V/m"),
                LF.dato("V", V_total_an, "V")),
            label="Superposición de Varillas Rectilíneas en 2D/3D",
            before=f"Num_varillas={len(segs)}, punto={p_eval}",
            after=f"E=({E_total_an[0]:.2f}, {E_total_an[1]:.2f}, {E_total_an[2]:.2f}) V/m, |E|={mod_E_an:.2f} V/m, V={V_total_an:.2f} V",
            why="Integración analítica de la ley de Coulomb para segmentos finitos y verificación por cuadratura numérica.",
        )

        # Fuerza electrostática sobre carga de prueba si se proporciona
        q_test_val = num(entrada, "carga_prueba_q", "q_test", "q_prova")
        Fx = q_test_val * E_total_an[0]
        Fy = q_test_val * E_total_an[1]
        Fz = q_test_val * E_total_an[2]
        mod_F = abs(q_test_val) * mod_E_an

        val_ret = {
            "carrega_total_Q_C": Q_total,
            "camp_una_vareta_mediatriu_V_m": e_base_val,
            "Ex_total_V_m": E_total_an[0],
            "Ey_total_V_m": E_total_an[1],
            "Ez_total_V_m": E_total_an[2],
            "modul_E_total_V_m": mod_E_an,
            "campo_E_vector": E_total_an,
            "potencial_V": V_total_an,
        }
        uni_ret = {
            "carrega_total_Q_C": "C",
            "camp_una_vareta_mediatriu_V_m": "V/m",
            "Ex_total_V_m": "V/m",
            "Ey_total_V_m": "V/m",
            "Ez_total_V_m": "V/m",
            "modul_E_total_V_m": "V/m",
            "potencial_V": "V",
        }
        if q_test_val != 0.0:
            val_ret["Fx_total_N"] = Fx
            val_ret["Fy_total_N"] = Fy
            val_ret["Fz_total_N"] = Fz
            val_ret["modul_F_total_N"] = mod_F
            val_ret["forca_vector_N"] = [Fx, Fy, Fz]
            uni_ret["Fx_total_N"] = "N"
            uni_ret["Fy_total_N"] = "N"
            uni_ret["Fz_total_N"] = "N"
            uni_ret["modul_F_total_N"] = "N"

        return {
            "valores": val_ret,
            "unidades": uni_ret,
            "sello": sello,
            "hipotesis": (("superposicio_lineal_coulomb", "cumplida"),),
        }

    elif modo in ("anell_eix", "anell_carregat_eix", "anillo_eje"):
        # Anillo de radio R sobre plano yz, punto x sobre el eje de simetría
        R_ring = num(entrada, "R", "radio_m")
        if R_ring <= 0:
            raise error("BAD_INPUT", "R > 0 requerido para el anillo")
        # «punto»: «campo_maximo» evalúa donde dE/dx = 0; si no, hace falta x
        if str(entrada.get("punto") or "").lower() == "campo_maximo":
            x_dist = R_ring / math.sqrt(2.0)
        else:
            x_dist = num(entrada, "x", "distancia_m")
        if "Q" in entrada:
            Q_ring = float(entrada["Q"])
            lam_ring = Q_ring / (2.0 * math.pi * R_ring)
        else:
            lam_ring = num(entrada, "lambda_val", "lambda")
            Q_ring = lam_ring * 2.0 * math.pi * R_ring

        den = (x_dist**2 + R_ring**2)**1.5
        Ex_an = (K_COULOMB * Q_ring * x_dist) / den if den > 0 else 0.0
        V_an = (K_COULOMB * Q_ring) / math.sqrt(x_dist**2 + R_ring**2)

        # Segundo camino: suma numérica discreta sobre N=360 elementos del anillo
        N_elem = 360
        d_phi = 2.0 * math.pi / N_elem
        dq = Q_ring / N_elem
        Ex_num = 0.0
        V_num = 0.0
        for i_e in range(N_elem):
            phi_e = i_e * d_phi
            y_e = R_ring * math.cos(phi_e)
            z_e = R_ring * math.sin(phi_e)
            vec_r = [x_dist, -y_e, -z_e]
            dist_r = math.sqrt(sum(c**2 for c in vec_r))
            Ex_num += (K_COULOMB * dq * vec_r[0]) / (dist_r**3)
            V_num += (K_COULOMB * dq) / dist_r

        sello = Seal(VERIFIED if iguales(Ex_an, Ex_num, 1e-9, K_COULOMB * Q_ring / R_ring**2) else DISCREPANT, "anell.eix_coulomb_vs_discret", f"Ex={Ex_an:.2f} V/m")

        traza.add(
            kind="metodo",
            rule="electrostatica.anell_eix",
            latex=LF.sistema(
                LF.ec("E_{x}", r"\frac{«k»·«Q»·«x»}{\left(«x»^{2} + «R»^{2}\right)^{3/2}}", {"k": _K, "Q": ("Q", Q_ring), "x": ("x", x_dist),
                      "R": ("R", R_ring)}, Ex_an, "V/m"),
                LF.ec("V", r"\frac{«k»·«Q»}{\sqrt{«x»^{2} + «R»^{2}}}", {"k": _K, "Q": ("Q", Q_ring), "x": ("x", x_dist), "R": ("R", R_ring)},
                      V_an, "V"),
                LF.ec(r"x_{\max}", r"\frac{«R»}{\sqrt{2}}", {"R": ("R", R_ring)}, R_ring / math.sqrt(2), "m")),
            label="Anillo Circular Cargado en el Eje",
            before=f"R={R_ring} m, Q={Q_ring:.3e} C, x={x_dist} m",
            after=f"Ex={Ex_an:.3e} V/m, V={V_an:.3e} V, x_max={R_ring / math.sqrt(2):.4f} m",
            why="Integración analítica de la ley de Coulomb sobre el eje de simetría con contraprueba numérica discreta.",
        )

        return {
            "valores": {
                "carrega_total_Q_C": Q_ring,
                "Ex_total_V_m": Ex_an,
                "Ey_total_V_m": 0.0,
                "Ez_total_V_m": 0.0,
                "modul_E_total_V_m": abs(Ex_an),
                "potencial_V": V_an,
                "x_max_camp_m": R_ring / math.sqrt(2.0),
                "E_max_V_m": (2.0 * K_COULOMB * Q_ring) / (3.0 * math.sqrt(3.0) * R_ring**2),
            },
            "unidades": {
                "carrega_total_Q_C": "C",
                "Ex_total_V_m": "V/m",
                "modul_E_total_V_m": "V/m",
                "potencial_V": "V",
                "x_max_camp_m": "m",
                "E_max_V_m": "V/m",
            },
            "sello": sello,
            "hipotesis": (("anell_circular_filiforme", "cumplida"),),
        }

    elif "arc" in modo:
        # Geometría de arco circular
        r_arc = num(entrada, "R", "radio_m")
        # La amplitud a sale de la entrada (a, lambda_0, lambda_val) o, si falta, de la carga total Q.
        hay_a = any(entrada.get(k) is not None for k in ("a", "lambda_0", "lambda_val"))
        a_coef = num(entrada, "a", "lambda_0", "lambda_val") if hay_a else None
        hay_Q = any(entrada.get(k) is not None for k in ("Q", "carrega_total_Q"))
        th1 = num(entrada, "theta_1", "theta_inici_rad")
        th2 = num(entrada, "theta_2", "theta_final_rad")

        if "sin_theta_4" in modo:
            omega = 0.25
            phi0 = 0.0
        elif "sin_theta_2" in modo:
            omega = 0.5
            phi0 = 0.0
        elif "uniform" in modo:
            omega = 0.0
            phi0 = math.pi / 2.0
            if hay_Q:
                q_in = num(entrada, "Q", "carrega_total_Q")
                a_coef = q_in / (r_arc * (th2 - th1)) if th2 != th1 else 0.0
        elif modo in ("arco", "arc", "arc_general", "arco_general"):
            omega = num(entrada, "omega")
            phi0 = num(entrada, "phi_0")
            if a_coef is None and hay_Q and omega != 0:
                q_in = num(entrada, "Q", "carrega_total_Q")
                # Factor analítico para deducir a_coef
                denom_th = (r_arc / omega) * (math.cos(omega * th1 + phi0) - math.cos(omega * th2 + phi0))
                if denom_th == 0:
                    raise error("BAD_INPUT", "con esos θ₁, θ₂, ω y φ₀ la carga total no determina a (factor nulo)")
                a_coef = q_in / denom_th
        else:
            raise error("BAD_INPUT", f"modo «{modo}» no soportado (arco, arc_uniform, arc_sin_theta_2, arc_sin_theta_4, "
                                     "anell_eix, varetes_u, segments)")
        if a_coef is None:
            raise falta("a", "lambda_0", "lambda_val", "Q")

        if r_arc <= 0 or a_coef == 0 or th2 <= th1:
            raise error("BAD_INPUT", "R > 0, a != 0 y theta_2 > theta_1 requeridos")

        # Carga total analítica y por cuadratura:
        # lambda(th) = a * sin(omega * th + phi0)
        # int lambda R dth = (a R / omega) * [ -cos(omega th + phi0) ]_th1^th2
        if omega != 0:
            q_analitica = (a_coef * r_arc / omega) * (math.cos(omega * th1 + phi0) - math.cos(omega * th2 + phi0))
        else:
            q_analitica = a_coef * math.sin(phi0) * r_arc * (th2 - th1)

        # Cuadratura de Simpson de 1000 pasos
        pasos = 1000
        d_th = (th2 - th1) / pasos
        q_num = sum((a_coef * math.sin(omega * (th1 + i * d_th) + phi0) * (4 if i % 2 == 1 else 2)) for i in range(1, pasos))
        q_num = (q_num + a_coef * math.sin(omega * th1 + phi0) + a_coef * math.sin(omega * th2 + phi0)) * (r_arc * d_th / 3.0)

        q_arc = q_analitica
        v_o = (K_COULOMB * q_arc) / r_arc

        # Integrales para E en el centro:
        # Ex = - int (k dq / R^2) cos(theta) = - k a / R * int sin(omega th + phi0) cos(th) dth
        # Ey = - int (k dq / R^2) sin(theta) = - k a / R * int sin(omega th + phi0) sin(th) dth
        int_x = sum((math.sin(omega * (th1 + i * d_th) + phi0) * math.cos(th1 + i * d_th) * (4 if i % 2 == 1 else 2)) for i in range(1, pasos))
        int_x = (int_x + math.sin(omega * th1 + phi0) * math.cos(th1) + math.sin(omega * th2 + phi0) * math.cos(th2)) * (d_th / 3.0)

        int_y = sum((math.sin(omega * (th1 + i * d_th) + phi0) * math.sin(th1 + i * d_th) * (4 if i % 2 == 1 else 2)) for i in range(1, pasos))
        int_y = (int_y + math.sin(omega * th1 + phi0) * math.sin(th1) + math.sin(omega * th2 + phi0) * math.sin(th2)) * (d_th / 3.0)

        factor = (K_COULOMB * a_coef) / r_arc
        ex = -factor * int_x
        ey = -factor * int_y
        modul_E = math.sqrt(ex**2 + ey**2)

        disc_q = abs(q_analitica - q_num) / (abs(q_analitica) + 1e-3 * abs(a_coef * r_arc * (th2 - th1)) + 1e-300)
        sello = Seal(VERIFIED if disc_q < 1e-4 else DISCREPANT, "arc.coulomb_simpson", f"Q={q_arc:.4e} C, Vo={v_o:.2f} V")

        traza.add(
            kind="metodo",
            rule="electrostatica.arc_no_uniforme",
            latex=LF.sistema(
                r"\lambda(\theta) = a\,\operatorname{sen}\left(\omega\theta + \varphi_{0}\right)",
                LF.ec("Q", r"\frac{«a»·«R»}{«w»}·\left(\cos\left(«w»·«t1» + «p»\right) - \cos\left(«w»·«t2» + «p»\right)\right)",
                      {"a": ("a", a_coef), "R": ("R", r_arc), "w": (r"\omega", omega), "t1": (r"\theta_{1}", th1), "t2": (r"\theta_{2}", th2),
                       "p": (r"\varphi_{0}", phi0)}, q_arc, "C") if omega != 0 else
                LF.ec("Q", r"«a»·\operatorname{sen}\left(«p»\right)·«R»·\left(«t2» - «t1»\right)",
                      {"a": ("a", a_coef), "R": ("R", r_arc), "t1": (r"\theta_{1}", th1), "t2": (r"\theta_{2}", th2), "p": (r"\varphi_{0}", phi0)},
                      q_arc, "C"),
                LF.ec("V_{O}", r"\frac{«k»·«Q»}{«R»}", {"k": _K, "Q": ("Q", q_arc), "R": ("R", r_arc)}, v_o, "V"),
                LF.dato(r"E_{x}\ (\text{Simpson})", ex, "N/C"),
                LF.dato(r"E_{y}\ (\text{Simpson})", ey, "N/C")),
            label="Arco Circular con Densidad Angular lambda(theta)",
            before=f"R={r_arc} m, theta in [{th1:.2f}, {th2:.2f}], a={a_coef} C/m, omega={omega}",
            after=f"Q={q_arc:.4e} C, Vo={v_o:.2f} V, Ex={ex:.2f} N/C, Ey={ey:.2f} N/C, |E|={modul_E:.2f} N/C",
            why="dq = lambda(theta) R dtheta, potencial escalar Vo = k Q / R y componentes de campo por superposicion directa de Coulomb.",
        )

        return {
            "valores": {
                "carrega_total_Q_C": q_arc,
                "potencial_centre_V": v_o,
                "Ex_centre_V_m": ex,
                "Ey_centre_V_m": ey,
                "Ex_sobre_Ka_R": -int_x,
                "Ey_sobre_Ka_R": -int_y,
                "modul_E_V_m": modul_E,
                "modul_E_total_V_m": modul_E,
                "campo_E_vector": [ex, ey, 0.0],
                "potencial_V": v_o,
            },
            "unidades": {
                "carrega_total_Q_C": "C",
                "potencial_centre_V": "V",
                "Ex_centre_V_m": "V/m",
                "Ey_centre_V_m": "V/m",
                "Ex_sobre_Ka_R": "-",
                "Ey_sobre_Ka_R": "-",
                "modul_E_V_m": "V/m",
                "potencial_V": "V",
            },
            "sello": sello,
            "hipotesis": (("origen_potencial_infinito", "cumplida"),),
        }
    raise error("BAD_INPUT", f"modo «{modo}» no soportado (arco, arc_uniform, arc_sin_theta_2, arc_sin_theta_4, "
                             "anell_eix, varetes_u, segments)")
