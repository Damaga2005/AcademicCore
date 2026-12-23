# SPDX-License-Identifier: MIT
"""Enumeración explícita de regiones (CORTE, TRIODO, SATURACION) para MOSFET y JFET.

Cierra los límites parciales de MOSFET/JFET en ``CIRCUITS_INVENTARIO_FAMILIAS.md``:
- Enumera las tres regiones (``CORTE``, ``SATURACION``, ``TRIODO``) resolviendo
  la ecuación exacta de cada región en ``Decimal`` a 50 cifras (sin ``float``),
  refutando las regiones inconsistentes con la desigualdad violada en la ``Traza``
  y confirmando las consistentes con holgura explícita.
- Soporta MOSFET de enriquecimiento (``Vth > 0``) y vaciamiento (``Vth <= 0``),
  NMOS/PMOS, y JFET de canal N/P (``Idss``, ``Vp``).
- Calcula también la característica de transferencia por regiones
  ``calc_caracteristica_fet`` con los puntos exactos de transición entre regiones.
"""

from __future__ import annotations

from decimal import Decimal

from academic_core.domain.circuits.circuits.calc_dispositivos import _num, _q
from academic_core.domain.circuits.circuits.calculadoras import (
    CALC,
    Calculadora,
    _res,
    registra,
)
from academic_core.domain.circuits.circuits.contrato import (
    EntradaInvalida,
    Traza,
    con_precision,
)

ESTADOS_FET = ("CORTE", "SATURACION", "TRIODO")


def _raices_cuadratica(a: Decimal, b: Decimal, c: Decimal) -> list[Decimal]:
    """Raíces reales de a·x² + b·x + c = 0 en Decimal de alta precisión."""
    if a == 0:
        return [] if b == 0 else [-c / b]
    disc = b * b - Decimal(4) * a * c
    if disc < 0:
        return []
    if disc == 0:
        return [-b / (Decimal(2) * a)]
    s = disc.sqrt()
    return [(-b - s) / (Decimal(2) * a), (-b + s) / (Decimal(2) * a)]


def _id_modelo_independiente(
    tipo: str, vgs: Decimal, vds: Decimal, p1: Decimal, p2: Decimal
) -> tuple[str, Decimal]:
    """Evaluador independiente de I_D(V_GS, V_DS) en coordenadas normalizadas (N-canal).

    Para MOSFET: p1 = K (A/V²), p2 = Vth (V).
    Para JFET: p1 = Idss (A), p2 = Vp_mag = |Vp| (V) con Vp = -Vp_mag.
    """
    if tipo == "MOSFET":
        vov = vgs - p2
        if vov <= 0:
            return "CORTE", Decimal(0)
        if vds >= vov:
            return "SATURACION", p1 * vov * vov
        return "TRIODO", p1 * (Decimal(2) * vov * vds - vds * vds)
    # JFET: Vp = -p2 < 0
    vp_mag = p2
    vov = vgs + vp_mag  # Vgs - Vp
    if vov <= 0:
        return "CORTE", Decimal(0)
    k_eq = p1 / (vp_mag * vp_mag)
    if vds >= vov:
        return "SATURACION", k_eq * vov * vov
    return "TRIODO", k_eq * (Decimal(2) * vov * vds - vds * vds)


registra(Calculadora(
    "CI-CALC-regiones-fet",
    "dispositivos",
    "MOSFET/JFET: enumeración exhaustiva de regiones (CORTE, SATURACION, TRIODO) con pasos",
    (
        ("tipo", "MOSFET | JFET"),
        ("vdd", "V"),
        ("vg", "V"),
        ("rd", "Ω"),
        ("rs", "Ω"),
        ("param1", "A/V² (K=Kp/2) o A (Idss)"),
        ("param2", "V (Vth o Vp)"),
        ("polaridad", "N | P"),
    ),
    ("region", "ID", "VGS", "VDS", "regiones_probadas", "soluciones"),
    "Enumera CORTE, SATURACION y TRIODO resolviendo la cuadrática exacta de cada región y comprobando sus desigualdades",
    "canal largo (λ = 0), corriente de puerta nula (IG = 0); MOSFET admite enriquecimiento (Vth > 0) y vaciamiento (Vth <= 0)",
    "evaluación directa de I_D(V_GS, V_DS) y balance de la malla V_DD = I_D·(R_D + R_S) + V_DS",
    "DC",
))


def calc_regiones_fet(
    tipo: str,
    vdd: str,
    vg: str,
    rd: str,
    rs: str,
    param1: str,
    param2: str,
    polaridad: str = "N",
):
    """Enumera CORTE, SATURACION y TRIODO para un MOSFET o JFET polarizado con (Vdd, Vg, Rd, Rs).

    - ``tipo``: ``"MOSFET"`` (``param1 = K = 0.5·Kp`` en A/V², ``param2 = Vth`` en V;
      ``Vth <= 0`` corresponde a MOSFET de vaciamiento) o ``"JFET"``
      (``param1 = Idss`` en A, ``param2 = Vp`` en V; ``Vp < 0`` en canal N, ``Vp > 0`` en canal P).
    - ``polaridad``: ``"N"`` (NMOS/NJFET) o ``"P"`` (PMOS/PJFET).
    """
    calc = CALC["CI-CALC-regiones-fet"]
    t_norm = str(tipo).strip().upper()
    if t_norm not in ("MOSFET", "JFET"):
        raise EntradaInvalida(f"tipo {tipo!r} inválido; usa 'MOSFET' o 'JFET'")
    pol = str(polaridad).strip().upper()
    if pol in ("NMOS", "NJFET"):
        pol = "N"
    elif pol in ("PMOS", "PJFET"):
        pol = "P"
    if pol not in ("N", "P"):
        raise EntradaInvalida(f"polaridad {polaridad!r} inválida; usa 'N' o 'P'")

    Vdd = _q(vdd, "V", "vdd")
    Vg = _q(vg, "V", "vg")
    Rd = _q(rd, "ohm", "rd")
    Rs = _q(rs, "ohm", "rs")
    if Rd < 0 or Rs < 0:
        raise EntradaInvalida("R_D y R_S deben ser >= 0")

    # Normalizar a coordenadas equivalentes de canal N (magnitudes positivas de alimentación)
    sgn = Decimal(1) if pol == "N" else Decimal(-1)
    Vdd_n = sgn * Vdd
    Vg_n = sgn * Vg
    if Vdd_n < 0:
        raise EntradaInvalida("La alimentación V_DD debe tener signo coherente con la polaridad")

    if t_norm == "MOSFET":
        K = _num(param1, "K")
        Vth_raw = _q(param2, "V", "Vth")
        if K <= 0:
            raise EntradaInvalida("K = Kp/2 debe ser > 0")
        Vth_n = sgn * Vth_raw
        p1_eval, p2_eval = K, Vth_n
        v_umbral_n = Vth_n
    else:
        Idss = _q(param1, "A", "Idss")
        Vp_raw = _q(param2, "V", "Vp")
        if Idss <= 0:
            raise EntradaInvalida("Idss debe ser > 0")
        if pol == "N" and Vp_raw >= 0:
            raise EntradaInvalida("En JFET canal N, V_P debe ser < 0")
        if pol == "P" and Vp_raw <= 0:
            raise EntradaInvalida("En JFET canal P, V_P debe ser > 0")
        vp_mag = abs(Vp_raw)
        K = Idss / (vp_mag * vp_mag)
        p1_eval, p2_eval = Idss, vp_mag
        v_umbral_n = -vp_mag

    tr = Traza()
    regiones_probadas: dict[str, dict] = {}
    soluciones: list[dict] = []
    tol = Decimal("1e-24")

    with con_precision():
        Rtot = Rd + Rs
        tr.anade(
            "modelo",
            "I_D = K·(V_GS − V_u)² en saturación; K·[2(V_GS−V_u)V_DS − V_DS²] en triodo",
            despues=f"tipo={t_norm} ({pol}), K={K:.6g} A/V², V_u={v_umbral_n:.6g} V, R_D+R_S={Rtot:.6g} Ω",
            motivo="unificamos MOSFET (enriquecimiento/vaciamiento) y JFET bajo la misma ley cuadrática",
        )

        # 1. CORTE: Id = 0 => Vgs = Vg_n, Vds = Vdd_n
        id_c = Decimal(0)
        vgs_c = Vg_n
        vds_c = Vdd_n
        vov_c = vgs_c - v_umbral_n
        ok_c = vov_c <= tol
        regiones_probadas["CORTE"] = {
            "consistente": ok_c,
            "ID": id_c,
            "VGS": sgn * vgs_c,
            "VDS": sgn * vds_c,
            "holgura_V": -vov_c,
        }
        tr.anade(
            "hipotesis_CORTE",
            "Suponer CORTE: I_D = 0 => V_GS = V_G, V_DS = V_DD",
            despues=(
                f"V_ov = {vov_c:.6g} V -> {'CONFIRMADO' if ok_c else 'REFUTADO (V_GS > V_umbral)'}"
            ),
            motivo="el canal solo está cortado si la sobretensión V_GS − V_umbral <= 0",
        )
        if ok_c:
            soluciones.append({
                "region": "CORTE", "ID": id_c, "VGS": sgn * vgs_c, "VDS": sgn * vds_c
            })

        # 2. SATURACION: Vgs = Vg_n - Rs*Id, Id = K*(Vg_n - v_umbral_n - Rs*Id)^2
        v0 = Vg_n - v_umbral_n
        # K*Rs^2 * Id^2 - (2*K*Rs*v0 + 1)*Id + K*v0^2 = 0
        a_s = K * Rs * Rs
        b_s = -(Decimal(2) * K * Rs * v0 + Decimal(1))
        c_s = K * v0 * v0
        sat_ok = None
        for cand_id in _raices_cuadratica(a_s, b_s, c_s):
            if cand_id < -tol:
                continue
            vgs_s = Vg_n - Rs * cand_id
            vov_s = vgs_s - v_umbral_n
            vds_s = Vdd_n - Rtot * cand_id
            if vov_s >= -tol and vds_s >= vov_s - tol and vds_s >= -tol:
                sat_ok = (cand_id, vgs_s, vds_s, vds_s - vov_s)
                break
        if sat_ok is not None:
            id_s, vgs_s, vds_s, holg_s = sat_ok
            regiones_probadas["SATURACION"] = {
                "consistente": True,
                "ID": id_s,
                "VGS": sgn * vgs_s,
                "VDS": sgn * vds_s,
                "holgura_V": holg_s,
            }
            tr.anade(
                "hipotesis_SATURACION",
                "Suponer SATURACION: I_D = K·(V_G − I_D·R_S − V_u)²",
                despues=f"I_D = {id_s:.6g} A, V_GS = {sgn * vgs_s:.6g} V, V_DS = {sgn * vds_s:.6g} V -> CONFIRMADO",
                motivo="se verifican V_GS >= V_u y V_DS >= V_GS − V_u",
            )
            soluciones.append({
                "region": "SATURACION", "ID": id_s, "VGS": sgn * vgs_s, "VDS": sgn * vds_s
            })
        else:
            regiones_probadas["SATURACION"] = {
                "consistente": False,
                "motivo": "ninguna raíz real cumple V_GS >= V_u y V_DS >= V_GS − V_u",
            }
            tr.anade(
                "hipotesis_SATURACION",
                "Suponer SATURACION: I_D = K·(V_G − I_D·R_S − V_u)²",
                despues="REFUTADO (sin raíz consistente con V_DS >= V_ov >= 0)",
                motivo="la solución de saturación viola las desigualdades de la región",
            )

        # 3. TRIODO: Id = K*(2*(v0 - Rs*Id)*(Vdd_n - Rtot*Id) - (Vdd_n - Rtot*Id)^2)
        # Expandir en Id:
        # 2*(v0 - Rs*Id)*(Vdd_n - Rtot*Id) = 2*v0*Vdd_n - 2*(v0*Rtot + Rs*Vdd_n)*Id + 2*Rs*Rtot*Id^2
        # -(Vdd_n - Rtot*Id)^2 = -Vdd_n^2 + 2*Vdd_n*Rtot*Id - Rtot^2*Id^2
        # Suma * K - Id = 0:
        a_t = K * (Decimal(2) * Rs * Rtot - Rtot * Rtot)
        b_t = K * (Decimal(2) * Vdd_n * Rtot - Decimal(2) * (v0 * Rtot + Rs * Vdd_n)) - Decimal(1)
        c_t = K * (Decimal(2) * v0 * Vdd_n - Vdd_n * Vdd_n)
        tri_ok = None
        for cand_id in _raices_cuadratica(a_t, b_t, c_t):
            if cand_id < -tol:
                continue
            vgs_t = Vg_n - Rs * cand_id
            vov_t = vgs_t - v_umbral_n
            vds_t = Vdd_n - Rtot * cand_id
            if vov_t > tol and -tol <= vds_t < vov_t - tol:
                tri_ok = (cand_id, vgs_t, vds_t, vov_t - vds_t)
                break
        if tri_ok is not None:
            id_t, vgs_t, vds_t, holg_t = tri_ok
            regiones_probadas["TRIODO"] = {
                "consistente": True,
                "ID": id_t,
                "VGS": sgn * vgs_t,
                "VDS": sgn * vds_t,
                "holgura_V": holg_t,
            }
            tr.anade(
                "hipotesis_TRIODO",
                "Suponer TRIODO: I_D = K·[2(V_GS − V_u)V_DS − V_DS²]",
                despues=f"I_D = {id_t:.6g} A, V_GS = {sgn * vgs_t:.6g} V, V_DS = {sgn * vds_t:.6g} V -> CONFIRMADO",
                motivo="se verifican V_GS > V_u y 0 <= V_DS < V_GS − V_u",
            )
            soluciones.append({
                "region": "TRIODO", "ID": id_t, "VGS": sgn * vgs_t, "VDS": sgn * vds_t
            })
        else:
            regiones_probadas["TRIODO"] = {
                "consistente": False,
                "motivo": "ninguna raíz real cumple V_GS > V_u y 0 <= V_DS < V_GS − V_u",
            }
            tr.anade(
                "hipotesis_TRIODO",
                "Suponer TRIODO: I_D = K·[2(V_GS − V_u)V_DS − V_DS²]",
                despues="REFUTADO (sin raíz consistente con 0 <= V_DS < V_ov)",
                motivo="la solución de triodo viola las desigualdades de la región",
            )

        if not soluciones:
            raise EntradaInvalida("Ninguna región (CORTE/SATURACION/TRIODO) resultó consistente")

        sol = soluciones[0]
        # Segundo camino independiente: evaluar I_D(V_GS, V_DS) y malla KVL
        reg_chk, id_chk = _id_modelo_independiente(
            t_norm, sgn * sol["VGS"], sgn * sol["VDS"], p1_eval, p2_eval
        )
        res_id = abs(id_chk - sol["ID"])
        res_kvl = abs(Vdd_n - sol["ID"] * Rtot - sgn * sol["VDS"])
        escala_i = max(Decimal("1e-9"), abs(sol["ID"]))
        escala_v = max(Decimal("1"), abs(Vdd_n))
        ok = (
            reg_chk == sol["region"]
            and res_id <= Decimal("1e-18") * escala_i
            and res_kvl <= Decimal("1e-18") * escala_v
        )
        det = (
            f"región {sol['region']} confirmada ({len(soluciones)} solución/es); "
            f"|ΔI_D|={res_id:.2e} A, |ΔKVL|={res_kvl:.2e} V"
            if ok
            else f"DIFIERE: reg_chk={reg_chk}, |ΔI_D|={res_id:.2e}"
        )

    return _res(
        calc,
        "Enumeración exhaustiva {CORTE, SATURACION, TRIODO}",
        {
            "region": sol["region"],
            "ID": sol["ID"],
            "VGS": sol["VGS"],
            "VDS": sol["VDS"],
            "regiones_probadas": regiones_probadas,
            "soluciones": tuple(soluciones),
            "n_soluciones": len(soluciones),
        },
        f"tipo={t_norm}({pol}), Vdd={vdd}, Vg={vg}, Rd={rd}, Rs={rs}",
        tr,
        ok,
        det,
        "A/V",
        hipotesis=("λ = 0 (canal largo)", "I_G = 0", "enumeración exhaustiva de 3 regiones"),
    )


registra(Calculadora(
    "CI-CALC-caracteristica-fet",
    "dispositivos",
    "MOSFET/JFET: característica de transferencia V_out(V_in) por regiones con puntos de transición",
    (
        ("tipo", "MOSFET | JFET"),
        ("vdd", "V"),
        ("rd", "Ω"),
        ("param1", "A/V² (K=Kp/2) o A (Idss)"),
        ("param2", "V (Vth o Vp)"),
    ),
    ("v_in_corte_sat", "v_in_sat_triodo", "v_out_sat_triodo", "tramos"),
    "Corte->Sat en V_in = V_u; Sat->Triodo cuando V_DS = V_GS − V_u => K·R_D·V_ov² + V_ov − V_DD = 0",
    "inversor / etapa surtidor común (R_S = 0, canal N, λ = 0)",
    "evaluación de calc_regiones_fet en puntos interiores de los tres tramos",
    "DC",
))


def calc_caracteristica_fet(
    tipo: str, vdd: str, rd: str, param1: str, param2: str
):
    """Puntos exactos de transición de la característica V_out(V_in) de un FET en surtidor común."""
    calc = CALC["CI-CALC-caracteristica-fet"]
    t_norm = str(tipo).strip().upper()
    if t_norm not in ("MOSFET", "JFET"):
        raise EntradaInvalida(f"tipo {tipo!r} inválido; usa 'MOSFET' o 'JFET'")
    Vdd = _q(vdd, "V", "vdd")
    Rd = _q(rd, "ohm", "rd")
    if Vdd <= 0 or Rd <= 0:
        raise EntradaInvalida("V_DD > 0 y R_D > 0")
    if t_norm == "MOSFET":
        K = _num(param1, "K")
        Vu = _q(param2, "V", "Vth")
        if K <= 0:
            raise EntradaInvalida("K > 0")
    else:
        Idss = _q(param1, "A", "Idss")
        Vp = _q(param2, "V", "Vp")
        if Idss <= 0 or Vp >= 0:
            raise EntradaInvalida("En JFET canal N, Idss > 0 y V_P < 0")
        K = Idss / (Vp * Vp)
        Vu = Vp

    tr = Traza()
    with con_precision():
        # Transición CORTE -> SATURACION: V_in = Vu, V_out = Vdd
        vin_cs = Vu
        # Transición SATURACION -> TRIODO: V_DD - R_D*K*V_ov^2 = V_ov
        # K*R_D*V_ov^2 + V_ov - V_DD = 0 (raíz positiva V_ov > 0)
        raices = [r for r in _raices_cuadratica(K * Rd, Decimal(1), -Vdd) if r > 0]
        if not raices:
            raise EntradaInvalida("No existe transición real SATURACION -> TRIODO")
        vov_st = raices[0]
        vin_st = Vu + vov_st
        vout_st = vov_st
        tr.anade(
            "transicion_corte_sat",
            "V_in,CS = V_u; V_out = V_DD",
            despues=f"V_in,CS = {vin_cs:.6g} V, V_out = {Vdd:.6g} V",
            motivo="el canal comienza a conducir cuando V_GS alcanza el umbral V_u",
        )
        tr.anade(
            "transicion_sat_triodo",
            "K·R_D·V_ov² + V_ov − V_DD = 0",
            despues=f"V_ov = {vov_st:.6g} V => V_in,ST = {vin_st:.6g} V, V_out,ST = {vout_st:.6g} V",
            motivo="en la frontera saturación/triodo se cumple V_DS = V_GS − V_u = V_ov",
        )
        # Segundo camino: probar calc_regiones_fet en un punto interior de cada tramo
        p_corte = vin_cs - Decimal("0.5")
        p_sat = (vin_cs + vin_st) / Decimal(2)
        p_tri = vin_st + Decimal("0.5")
        r_c = calc_regiones_fet(t_norm, vdd, f"{p_corte} V", rd, "0 ohm", param1, param2)
        r_s = calc_regiones_fet(t_norm, vdd, f"{p_sat} V", rd, "0 ohm", param1, param2)
        r_t = calc_regiones_fet(t_norm, vdd, f"{p_tri} V", rd, "0 ohm", param1, param2)
        ok = (
            r_c.valor["region"] == "CORTE"
            and r_s.valor["region"] == "SATURACION"
            and r_t.valor["region"] == "TRIODO"
        )
        det = (
            "los tres tramos (CORTE, SATURACION, TRIODO) verificados en puntos interiores"
            if ok
            else f"DIFIERE: ({r_c.valor['region']}, {r_s.valor['region']}, {r_t.valor['region']})"
        )

    tramos = (
        {"region": "CORTE", "vin_max": vin_cs, "vout_const": Vdd},
        {"region": "SATURACION", "vin_min": vin_cs, "vin_max": vin_st, "vout_en_st": vout_st},
        {"region": "TRIODO", "vin_min": vin_st},
    )
    return _res(
        calc,
        "V_in,CS = V_u; K·R_D·V_ov² + V_ov − V_DD = 0",
        {
            "v_in_corte_sat": vin_cs,
            "v_in_sat_triodo": vin_st,
            "v_out_sat_triodo": vout_st,
            "tramos": tramos,
        },
        f"tipo={t_norm}, Vdd={vdd}, Rd={rd}",
        tr,
        ok,
        det,
        "V",
        hipotesis=("etapa surtidor común (R_S = 0, canal N, λ = 0)",),
    )
