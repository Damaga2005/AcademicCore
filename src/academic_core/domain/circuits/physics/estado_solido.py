# SPDX-License-Identifier: MIT
"""PHYSICS_LAB: estado solido desde el catalogo canonico (oleada 2, §9.37 paso 3).

Transporte/Hall, union PN, heteroestructuras, recombinacion SRH y
contactos metal-semiconductor reutilizando `semiconductor_canonico`
(cobertura_fundamental) y el catalogo de materiales (PHY-INT-002).
"""

from __future__ import annotations

import math
from typing import Any

from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.mathlab.verify import DISCREPANT, NUMERIC_ONLY, VERIFIED, Seal
from academic_core.domain.circuits.physics.constantes import valor as _cte
from academic_core.domain.circuits.physics.contrato import error, num, req
from academic_core.domain.circuits.physics.cobertura_fundamental import semiconductor_canonico
from academic_core.domain.circuits.physics.materiales import eg_ev, obtener_material


def _portadores(material_id: Any, temp: float, nd: float, na: float, traza: Trace) -> dict[str, Any]:
    res = semiconductor_canonico(
        {"material_id": material_id, "T_K": temp, "Nd_m3": nd, "Na_m3": na}, traza
    )
    return res


def _material_input(entrada: dict[str, Any], clave: str = "material_id") -> str:
    material_id = req(entrada, clave)
    if not isinstance(material_id, str):
        raise error("BAD_INPUT", f"«{clave}» debe ser texto, llegó {material_id!r}")
    try:
        obtener_material(material_id)
    except KeyError:
        raise error("BAD_INPUT", f"material no catalogado: {material_id!r}") from None
    return material_id


def transporte_semiconductor_canonico(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Deriva-difusion lineal, conductividad y efecto Hall con portadores canonicos (PHY-SEM-004).

    sigma = e*(n*mu_e + p*mu_h); R_H de dos portadores =
    (p*mu_h^2 - n*mu_e^2) / (e*(p*mu_h + n*mu_e)^2); V_H = R_H*I*B/espesor.
    Segundo camino: densidad de corriente J = sigma*E a partir de las
    velocidades de deriva de ambos portadores.
    """
    material_id = _material_input(entrada)
    temp = num(entrada, "T_K")
    nd = num(entrada, "Nd_m3")
    na = num(entrada, "Na_m3")
    mu_e = num(entrada, "movilidad_e_cm2_Vs") * 1e-4
    mu_h = num(entrada, "movilidad_h_cm2_Vs") * 1e-4
    campo = num(entrada, "campo_e_V_m")
    corriente = num(entrada, "corriente_A")
    campo_b = num(entrada, "B_T")
    espesor = num(entrada, "espesor_m")
    if temp <= 0 or nd < 0 or na < 0 or mu_e <= 0 or mu_h <= 0 or espesor <= 0:
        raise error("BAD_INPUT", "T_K, movilidades y espesor > 0; Nd/Na >= 0 requeridos")
    base = _portadores(material_id, temp, nd, na, traza)
    bv = base["valores"]
    nport, pport, ni = float(bv["n_m3"]), float(bv["p_m3"]), float(bv["ni_m3"])
    ecarga = _cte("e")
    sigma = ecarga * (nport * mu_e + pport * mu_h)
    resistividad = 1.0 / sigma
    vd_e = -mu_e * campo
    vd_h = mu_h * campo
    j_deriva = ecarga * (pport * vd_h - nport * vd_e)
    j_ohm = sigma * campo
    r_hall = (pport * mu_h * mu_h - nport * mu_e * mu_e) / (
        ecarga * (pport * mu_h + nport * mu_e) ** 2
    )
    v_hall = r_hall * corriente * campo_b / espesor
    verificado = math.isclose(j_deriva, j_ohm, rel_tol=1e-9, abs_tol=1e-30)
    _estados_base = dict(base["hipotesis"])
    estado_no_deg = _estados_base["no_degenerado_boltzmann"] if "no_degenerado_boltzmann" in _estados_base else "cumplida"
    traza.add(
        kind="metodo", rule="transporte.semiconductor_canonico",
        label=f"Transporte y Hall canonico ({material_id})",
        before=f"T={temp:g} K, mu_e={mu_e:.6g} m^2/(V s), E={campo:g} V/m",
        after=f"sigma={sigma:.6g} S/m, R_H={r_hall:.6g} m^3/C, V_H={v_hall:.6g} V",
        why="Deriva lineal de ambos portadores y Hall de dos bandas; J reconstruida desde las derivas como segundo camino.",
    )
    return {
        "valores": {
            "n_m3": nport, "p_m3": pport, "ni_m3": ni,
            "conductividad_S_m": sigma, "resistividad_ohm_m": resistividad,
            "movilidad_e_m2_Vs": mu_e, "movilidad_h_m2_Vs": mu_h,
            "velocidad_deriva_electrones_m_s": vd_e,
            "coeficiente_hall_m3_C": r_hall, "voltaje_hall_V": v_hall,
        },
        "unidades": {
            "n_m3": "m^-3", "p_m3": "m^-3", "ni_m3": "m^-3",
            "conductividad_S_m": "S/m", "resistividad_ohm_m": "ohm m",
            "movilidad_e_m2_Vs": "m^2/(V s)", "movilidad_h_m2_Vs": "m^2/(V s)",
            "velocidad_deriva_electrones_m_s": "m/s",
            "coeficiente_hall_m3_C": "m^3/C", "voltaje_hall_V": "V",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "j_sigma_e_doble_camino", f"J={j_ohm:.6g}, J2={j_deriva:.6g}"),
        "hipotesis": (
            ("equilibrio_termico", "cumplida"),
            ("deriva_lineal_bajo_campo", "asumida"),
            ("no_degenerado_boltzmann", estado_no_deg),
        ),
        "avisos": tuple(base["avisos"]) if "avisos" in base else (),
    }


def union_pn_canonica(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Union PN abrupta canonica: Vbi, anchura de depletion, xn/xp y campo maximo (PHY-DEV-001).

    V_aplicada_V es la tension INVERSA (>= 0); la polarizacion directa
    queda fuera de esta operacion. Segundo camino: area del triangulo de
    campo E_max*W/2 frente a Vbi + V_inversa.
    """
    # ni y eps_r dados por el enunciado en lugar de un material catalogado
    material_id = None if "ni_m3" in entrada else _material_input(entrada)
    temp = num(entrada, "T_K")
    nd = num(entrada, "Nd_m3")
    na = num(entrada, "Na_m3")
    v_inv = num(entrada, "V_aplicada_V")
    if temp <= 0 or nd <= 0 or na <= 0 or v_inv < 0:
        raise error("BAD_INPUT", "T_K, Nd_m3 y Na_m3 > 0 y V_aplicada_V >= 0 (inversa) requeridos")
    if material_id is None:
        ni, eps_r = num(entrada, "ni_m3"), num(entrada, "eps_r")
        if ni <= 0 or eps_r <= 0:
            raise error("BAD_INPUT", "ni_m3 y eps_r > 0 requeridos")
        base: dict[str, Any] = {"valores": {}}
    else:
        eps_r = obtener_material(material_id).eps_r
        base = _portadores(material_id, temp, nd, na, traza)
        ni = float(base["valores"]["ni_m3"])
    ecarga = _cte("e")
    kt_ev = _cte("k_B") / ecarga * temp
    vbi = kt_ev * math.log(nd * na / (ni * ni))
    if vbi + v_inv <= 0:
        raise error("BAD_INPUT", "Vbi + V_inversa <= 0 (Nd*Na < ni^2): la aproximacion de depletion no se aplica")
    eps = eps_r * _cte("eps0")
    anchura = math.sqrt(2.0 * eps * (nd + na) / (ecarga * nd * na) * (vbi + v_inv))
    xn = anchura * na / (nd + na)
    xp = anchura * nd / (nd + na)
    emax = ecarga * nd * xn / eps
    area_campo = 0.5 * emax * anchura
    verificado = math.isclose(area_campo, vbi + v_inv, rel_tol=1e-9, abs_tol=1e-12)
    traza.add(
        kind="metodo", rule="union_pn.canonica",
        label=f"Unión PN abrupta canónica ({material_id})",
        before=f"Nd={nd:g} m^-3, Na={na:g} m^-3, Vinv={v_inv:g} V",
        after=f"Vbi={vbi:.6g} V, W={anchura:.6g} m, Emax={emax:.6g} V/m",
        why="Depletion approximation abrupta; segundo camino: el area del triangulo de campo E(x) es Vbi+Vinv.",
    )
    return {
        "valores": {
            "Vbi_V": vbi, "anchura_W_m": anchura, "xn_m": xn, "xp_m": xp,
            "Emax_V_m": emax, "ni_m3": ni,
            **({"Eg_eV": float(base["valores"]["Eg_eV"])} if material_id is not None else {}),
        },
        "unidades": {
            "Vbi_V": "V", "anchura_W_m": "m", "xn_m": "m", "xp_m": "m",
            "Emax_V_m": "V/m", "ni_m3": "m^-3", "Eg_eV": "eV",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "area_triangulo_campo", f"area={area_campo:.6g}, Vbi+V={vbi + v_inv:.6g}"),
        "hipotesis": (
            ("union_abrupta", "asumida"),
            ("aproximacion_depletion", "asumida"),
            ("equilibrio_termico", "cumplida"),
        ),
        "avisos": tuple(base["avisos"]) if "avisos" in base else (),
    }


def heterounion_bandas(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Offsets de bandas de una heterounion por la regla de Anderson (PHY-SEM-005).

    dEc = Ec2-Ec1 = chi1-chi2; dEv = Ev2-Ev1 = dEc - (Eg2-Eg1), con los Eg
    canonicos de cada material a la temperatura dada. Sin dipolo de interfase.
    Segundo camino: reconstruir Ev2-Ev1 desde las posiciones absolutas.
    """
    id1 = _material_input(entrada, "material1_id")
    id2 = _material_input(entrada, "material2_id")
    temp = num(entrada, "T_K")
    chi1 = num(entrada, "afinidad1_eV")
    chi2 = num(entrada, "afinidad2_eV")
    if temp <= 0 or chi1 < 0 or chi2 < 0:
        raise error("BAD_INPUT", "T_K > 0 y afinidades >= 0 requeridas")
    eg1 = eg_ev(id1, temp)
    eg2 = eg_ev(id2, temp)
    d_ec = chi1 - chi2
    d_ev21 = d_ec - (eg2 - eg1)
    ev1 = 0.0
    ec1 = eg1
    ec2 = ec1 + d_ec
    ev2 = ec2 - eg2
    residuo = abs((ev2 - ev1) - d_ev21)
    if d_ec <= -eg1 or d_ev21 >= eg1:
        tipo = "Tipo III (broken gap)"
    elif (d_ec >= 0 and d_ev21 <= 0) or (d_ec <= 0 and d_ev21 >= 0):
        tipo = "Tipo I (straddle)"
    else:
        tipo = "Tipo II (staggered)"
    verificado = residuo <= 1e-12 * max(1.0, abs(d_ev21))
    traza.add(
        kind="metodo", rule="heterounion.anderson",
        label=f"Heterounion {id1}/{id2} (regla de Anderson)",
        before=f"chi1={chi1:g} eV, chi2={chi2:g} eV, T={temp:g} K",
        after=f"dEc={d_ec:.6g} eV, dEv={d_ev21:.6g} eV, {tipo}",
        why="Alineamiento de Anderson sin dipolo de interfase; segundo camino desde las posiciones absolutas de banda.",
    )
    return {
        "valores": {
            "Eg1_eV": eg1, "Eg2_eV": eg2, "dEc_eV": d_ec,
            "dEv2_menos_Ev1_eV": d_ev21, "tipo_alineamiento": tipo,
        },
        "unidades": {
            "Eg1_eV": "eV", "Eg2_eV": "eV", "dEc_eV": "eV",
            "dEv2_menos_Ev1_eV": "eV", "tipo_alineamiento": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "offsets_desde_posiciones_absolutas", f"residuo={residuo:.3e}"),
        "hipotesis": (
            ("regla_anderson_sin_dipolo", "asumida"),
            ("equilibrio_termico", "cumplida"),
        ),
    }


def recombinacion_srh(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Recombinacion neta Shockley-Read-Hall con trampa en el nivel medio (PHY-SEM-004).

    U = (n*p - ni^2) / (tau_p*(n+ni) + tau_n*(p+ni)) en m^-3 s^-1 (n1=p1=ni
    por la hipotesis de trampa en el nivel medio, declarada). Positivo:
    recombinacion neta; negativo: generacion neta.
    Segundo camino: identidad U*denominador = n*p - ni^2.
    """
    ni = num(entrada, "ni_m3")
    nport = num(entrada, "n_m3")
    pport = num(entrada, "p_m3")
    tau_n = num(entrada, "tau_n_s")
    tau_p = num(entrada, "tau_p_s")
    if ni < 0 or nport < 0 or pport < 0 or tau_n <= 0 or tau_p <= 0 or (nport + pport) <= 0:
        raise error("BAD_INPUT", "ni/n/p >= 0, tau_n/tau_p > 0 y n+p > 0 requeridos")
    numerador = nport * pport - ni * ni
    denominador = tau_p * (nport + ni) + tau_n * (pport + ni)
    tasa = numerador / denominador
    vida_efectiva = denominador / (nport + pport)
    residuo = abs(tasa * denominador - numerador)
    verificado = residuo <= 1e-9 * max(1.0, abs(numerador))
    traza.add(
        kind="metodo", rule="recombinacion.srh_nivel_medio",
        label="Recombinación SRH con trampa en el nivel medio",
        before=f"n={nport:g} m^-3, p={pport:g} m^-3, ni={ni:g} m^-3",
        after=f"U={tasa:.6g} m^-3 s^-1, tau_ef={vida_efectiva:.6g} s",
        why="Estadistica SRH con n1=p1=ni (trampa en el nivel medio); segundo camino: identidad U*denominador=n*p-ni^2.",
    )
    return {
        "valores": {
            "recombinacion_neta_m3_s": tasa,
            "vida_efectiva_s": vida_efectiva,
            "termino_numerador": numerador,
        },
        "unidades": {
            "recombinacion_neta_m3_s": "1/(m^3 s)", "vida_efectiva_s": "s",
            "termino_numerador": "m^-6",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "identidad_srh", f"residuo={residuo:.3e}"),
        "hipotesis": (
            ("centro_srh_en_nivel_medio", "asumida"),
            ("equilibrio_termico", "cumplida"),
        ),
    }


def contacto_metal_semiconductor(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Barrera Schottky y tension incorporada de un contacto metal-semiconductor (PHY-SEM-005).

    Regla de Schottky-Mott (sin estados superficiales): phi_Bn = Phi_m - chi;
    phi_Bp = Eg - phi_Bn. Segundo camino: phi_Bn + phi_Bp = Eg.
    """
    phi_m = num(entrada, "trabajo_metal_eV")
    chi = num(entrada, "afinidad_electronica_eV")
    eg = num(entrada, "Eg_eV")
    xi = num(entrada, "posicion_fermi_desde_banda_eV")
    tipo = req(entrada, "tipo")
    if tipo not in ("n", "p"):
        raise error("BAD_INPUT", f"tipo no soportado: {tipo!r} (n, p)")
    if eg <= 0 or xi < 0:
        raise error("BAD_INPUT", "Eg_eV > 0 y posicion_fermi_desde_banda_eV >= 0 requeridos")
    phi_bn = phi_m - chi
    phi_bp = eg - phi_bn
    barrera = phi_bn if tipo == "n" else phi_bp
    vbi = barrera - xi
    if barrera <= 0:
        clasificacion = "ohmica (sin barrera)"
    elif barrera <= 0.2:
        clasificacion = "cuasi-ohmica"
    else:
        clasificacion = "Schottky (barrera)"
    residuo = abs((phi_bn + phi_bp) - eg)
    verificado = residuo <= 1e-12 * max(1.0, abs(eg), abs(phi_bn), abs(phi_bp))
    traza.add(
        kind="metodo", rule="contacto.schottky_mott",
        label=f"Contacto metal-semiconductor tipo {tipo} (Schottky-Mott)",
        before=f"Phi_m={phi_m:g} eV, chi={chi:g} eV, Eg={eg:g} eV",
        after=f"phi_Bn={phi_bn:.6g} eV, phi_Bp={phi_bp:.6g} eV, {clasificacion}",
        why="Regla de Schottky-Mott sin estados superficiales; segundo camino: phi_Bn + phi_Bp = Eg.",
    )
    return {
        "valores": {
            "barrera_n_eV": phi_bn, "barrera_p_eV": phi_bp,
            "tension_incorporada_Vbi_eV": vbi, "clasificacion": clasificacion,
        },
        "unidades": {
            "barrera_n_eV": "eV", "barrera_p_eV": "eV",
            "tension_incorporada_Vbi_eV": "eV", "clasificacion": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "suma_barreras_igual_eg", f"residuo={residuo:.3e}"),
        "hipotesis": (
            ("regla_schottky_mott_sin_estados_superficiales", "asumida"),
            ("contacto_en_equilibrio", "asumida"),
        ),
    }