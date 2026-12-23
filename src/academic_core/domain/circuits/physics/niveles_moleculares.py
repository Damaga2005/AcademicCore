# SPDX-License-Identifier: MIT
"""Niveles moleculares rotovibracionales Dunham truncado declarado (PHYSICS_LAB, PHY-ATM-002). El dataset con fuente asociado vive en datos_espectroscopicos.py. Origen: funciones separadas por dominio desde huecos_fisica.py el 2026-12-13."""

from __future__ import annotations

import math
from typing import Any

from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.mathlab.verify import DISCREPANT, VERIFIED, Seal
from academic_core.domain.circuits.physics.constantes import valor as _cte
from academic_core.domain.circuits.physics.contraste import iguales
from academic_core.domain.circuits.physics.contrato import error, num, req, veredicto_con_redondeo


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
    verificado = math.isclose(n_onda_cm, n_onda_directo, rel_tol=1e-9)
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
    verificado = math.isclose(delta_e, term_vib + term_rot + term_acopl, rel_tol=1e-9)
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
    verificado = math.isclose(delta_e, term_vib + term_rot + term_acopl, rel_tol=1e-9)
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
    verificado = math.isclose(delta_e, term_vib + term_rot + term_acopl + term_centr, rel_tol=1e-9)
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


def niveles_moleculares_orden_superior(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta y_e/H_e de orden superior (PHY-ATM-002).

    E(v,J) = h·ν_e(v+1/2)(1−x_e(v+1/2)) + h·ν_e·y_e(v+1/2)³
             + h·B_e·J(J+1) − h·α_e(v+1/2)J(J+1)
             − h·D_e[J(J+1)]² + h·H_e[J(J+1)]³,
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
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj + h_e * jj ** 3)
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    term_vib = hpl * nu_e * (vv_f - vv_i)
    term_xe = -hpl * nu_e * x_e * (vv_f ** 2 - vv_i ** 2)
    term_ye = hpl * nu_e * y_e * (vv_f ** 3 - vv_i ** 3)
    term_rot = hpl * b_e * (jj_f - jj_i)
    term_acopl = -hpl * alfa_e * (vv_f * jj_f - vv_i * jj_i)
    term_d = -hpl * d_e * (jj_f ** 2 - jj_i ** 2)
    term_h = hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    verificado = math.isclose(
        delta_e, term_vib + term_xe + term_ye + term_rot + term_acopl + term_d + term_h,
        rel_tol=1e-9)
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


def niveles_moleculares_tercer_orden(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotovibracional hasta z_e/L_e de tercer orden (PHY-ATM-002).

    Extiende niveles_moleculares_orden_superior con los terminos de
    tercer orden suministrados, con la misma convencion declarada:
    E(v,J) = h·nu_e[(v+1/2)(1-xe(v+1/2)) + ye(v+1/2)^3 + ze(v+1/2)^4]
             + h·Be·J(J+1) - h·alfa_e(v+1/2)J(J+1)
             - h·De[J(J+1)]^2 + h·He[J(J+1)]^3 + h·Le[J(J+1)]^4,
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
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj + h_e * jj ** 3 + l_e * jj ** 4)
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
    term_h = hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_rot
                     + term_acopl + term_d + term_h + term_l)
    verificado = iguales(delta_e, suma_terminos, escala=abs(energia(v_ini, j_ini)))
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
             - h·De[J(J+1)]^2 + h·He[J(J+1)]^3 + h·Le[J(J+1)]^4
             + h·Me[J(J+1)]^5,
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
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj + h_e * jj ** 3
                      + l_e * jj ** 4 + m_e * jj ** 5)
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
    term_h = hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_rot
                     + term_acopl + term_d + term_h + term_l + term_m)
    verificado = iguales(delta_e, suma_terminos, escala=abs(energia(v_ini, j_ini)))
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
    + h·Ne[J(J+1)]^6 (rotacional), con ge (constante_g_e, adimensional)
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
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj + h_e * jj ** 3
                      + l_e * jj ** 4 + m_e * jj ** 5 + n_e * jj ** 6)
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
    term_h = hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_rot
                     + term_acopl + term_d + term_h + term_l + term_m + term_n)
    verificado = iguales(delta_e, suma_terminos, escala=abs(energia(v_ini, j_ini)))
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
    rotacional H_e) y + h·O_e[J(J+1)]^7 (rotacional), con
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
                      + b_e * jj - alfa_e * vv * jj - d_e * jj * jj + h_e * jj ** 3
                      + l_e * jj ** 4 + m_e * jj ** 5 + n_e * jj ** 6 + o_e * jj ** 7)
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
    term_h = hpl * h_e * (jj_f ** 3 - jj_i ** 3)
    term_l = hpl * l_e * (jj_f ** 4 - jj_i ** 4)
    term_m = hpl * m_e * (jj_f ** 5 - jj_i ** 5)
    term_n = hpl * n_e * (jj_f ** 6 - jj_i ** 6)
    term_o = hpl * o_e * (jj_f ** 7 - jj_i ** 7)
    suma_terminos = (term_vib + term_xe + term_ye + term_ze + term_fe + term_ge + term_he_vib
                     + term_rot + term_acopl + term_d + term_h + term_l + term_m + term_n + term_o)
    verificado = iguales(delta_e, suma_terminos, escala=abs(energia(v_ini, j_ini)))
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


def niveles_moleculares_dunham_completo(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Transicion rotovibracional con la suma Dunham completa (PHY-ATM-002).

    E(v,J) = h * suma_{l,j} Y_lj_Hz (v+1/2)^l [J(J+1)]^j, con los 44
    terminos de orden total 1..8 suministrados en Hz (sin truncamiento
    por separado: incluye los terminos cruzados Y21, Y12, ... que las
    ops de orden truncado omiten). Absorcion IR v->v+1, rama R/P.
    Segundo camino: deltaE como suma de las contribuciones agrupadas
    por grado vibracional l y numero de onda directo desde deltaE/(hc).
    """
    pares = [(l, j) for l in range(9) for j in range(9) if 1 <= l + j <= 8]
    coef = {(l, j): num(entrada, f"Y{l}{j}_Hz") for (l, j) in pares}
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
    if coef[(1, 0)] <= 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "Y10_Hz > 0 y J_inicial >= 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    def energia(v: int, j: int) -> float:
        vv = v + 0.5
        jj = j * (j + 1)
        return hpl * sum(c * vv ** l * jj ** j for (l, j), c in coef.items())
    delta_e = energia(v_ini + 1, j_fin) - energia(v_ini, j_ini)
    vv_i, vv_f = v_ini + 0.5, v_ini + 1.5
    jj_i, jj_f = j_ini * (j_ini + 1), j_fin * (j_fin + 1)
    suma_terminos = 0.0
    for l in range(9):
        suma_terminos += hpl * sum(
            coef[(l, j)] * (vv_f ** l * jj_f ** j - vv_i ** l * jj_i ** j)
            for j in range(9) if (l, j) in coef
        )
    verificado = iguales(delta_e, suma_terminos, escala=abs(energia(v_ini, j_ini)))
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    n_onda_cm = 1.0 / (lam * 100.0) if lam > 0 else 0.0
    n_onda_directo = delta_e / (hpl * c_luz * 100.0)
    # con transición no absorbente (delta_e <= 0) no hay número de onda que comparar
    verificado = verificado and (delta_e <= 0 or math.isclose(n_onda_cm, n_onda_directo, rel_tol=1e-9))
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_dunham_completo",
        label=f"Rotovibracional Dunham completo rama {rama}",
        before=f"Y10={coef[(1, 0)]:.6g} Hz, 44 terminos Ylj, v={v_ini}, J={j_ini}->{j_fin}",
        after=f"deltaE={delta_e:.6g} J (lambda={lam:.6g} m)",
        why="Suma Dunham completa suministrada (incluye terminos cruzados); segundo camino: suma de contribuciones por grado vibracional y numero de onda directo desde deltaE/(hc).",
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
        "sello": Seal(VERIFIED if verificado else veredicto_con_redondeo(delta_e, suma_terminos, max(abs(energia(v_ini + 1, j_fin)), abs(energia(v_ini, j_ini)))), "suma_por_grados_vibracionales", f"deltaE={delta_e:.6g}, suma={suma_terminos:.6g}"),
        "hipotesis": (
            ("coeficientes_Ylj_suministrados", "cumplida"),
            ("suma_dunham_completa_sin_truncamiento", "cumplida"),
        ),
    }
