# SPDX-License-Identifier: MIT
"""DL-15 (§22.3-E): nivel eléctrico CMOS, familias lógicas, VTC, potencia y colector abierto.

Todos los cálculos usan aritmética exacta :class:`decimal.Decimal` (cero ``float``).
Los parámetros de las familias lógicas incorporadas son **valores típicos didácticos** y deben
verificarse siempre en la hoja del fabricante.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.digital.boolean.expr import And, BoolExpr, Const, Not, Or, Var
from academic_core.errors import ValidationError

from academic_core.domain.digital.mensajes import m as _m, registrar

TEXTOS = {
    'dl.cmos.t01': 'valores típicos didácticos; verificar en la hoja del fabricante',
    'dl.cmos.t02': 'INVALID_CMOS: {p0} no puede ser booleano',
    'dl.cmos.t03': 'INVALID_CMOS: {p0} inválido: {p1}',
    'dl.cmos.t04': 'INVALID_CMOS: {p0} debe ser finito',
    'dl.cmos.t05': 'TTL 5 V (estándar didáctico)',
    'dl.cmos.t06': 'CMOS 5 V (estándar didáctico)',
    'dl.cmos.t07': 'LVCMOS 3,3 V (estándar didáctico)',
    'dl.cmos.t08': 'INVALID_CMOS: vdd, vtn, vtp_abs, kn y kp deben ser positivos',
    'dl.cmos.t09': 'INVALID_CMOS: puntos debe estar entre 5 y 201',
    'dl.cmos.t10': 'INVALID_CMOS: expresión no representable como puerta CMOS simple: {p0}',
    'dl.cmos.t11': 'INVALID_CMOS: una constante no requiere red CMOS',
    'dl.cmos.t12': 'INVALID_CMOS: fanout debe ser un entero >= 0',
    'dl.cmos.t13': 'INVALID_CMOS: c_cable no puede ser negativa',
    'dl.cmos.t14': 'INVALID_CMOS: parámetros de potencia fuera de dominio',
    'dl.cmos.t15': 'INVALID_CMOS: parámetros inválidos para dimensionado de pull-up',
    'dl.cmos.t16': 'INVALID_CMOS: t_subida_max debe ser positivo',
    'dl.cmos.t17': '1. R_min = (V_CC - V_OL_max) / I_OL_max = {p0} Ω.',
    'dl.cmos.t18': '2. R_max (DC) = (V_CC - V_OH_min) / I_IH_total = {p0} Ω.',
    'dl.cmos.t19': '3. R_max (RC) = {p0}.',
    'dl.cmos.t20': '4. Rango factible: [{p0}, {p1}] Ω ({p2}).',
    'dl.cmos.t21': 'no aplica',
}
registrar(TEXTOS)


NOTA_DIDACTICA = _m("dl.cmos.t01")


def _dec(val: Decimal | int | str, nombre: str) -> Decimal:
    if isinstance(val, bool):
        raise ValidationError(_m("dl.cmos.t02", p0=str(nombre)))
    try:
        d = val if isinstance(val, Decimal) else Decimal(str(val))
    except Exception as exc:
        raise ValidationError(_m("dl.cmos.t03", p0=str(nombre), p1=repr(val))) from exc
    if not d.is_finite():
        raise ValidationError(_m("dl.cmos.t04", p0=str(nombre)))
    return d


@dataclass(frozen=True)
class FamiliaLogica:
    """Parámetros eléctricos editables de una familia lógica (unidades SI: V, A, s, F)."""

    nombre: str
    vdd: Decimal
    v_il: Decimal
    v_ih: Decimal
    v_ol: Decimal
    v_oh: Decimal
    i_ol_max: Decimal
    i_oh_max: Decimal
    i_il_max: Decimal
    i_ih_max: Decimal
    t_phl: Decimal
    t_plh: Decimal
    c_in: Decimal
    r_out: Decimal
    nota: str = NOTA_DIDACTICA


FAMILIAS_LOGICAS: dict[str, FamiliaLogica] = {
    "TTL_5V": FamiliaLogica(
        nombre=_m("dl.cmos.t05"),
        vdd=Decimal("5.0"),
        v_il=Decimal("0.8"),
        v_ih=Decimal("2.0"),
        v_ol=Decimal("0.4"),
        v_oh=Decimal("2.4"),
        i_ol_max=Decimal("0.016"),
        i_oh_max=Decimal("0.0004"),
        i_il_max=Decimal("0.0016"),
        i_ih_max=Decimal("0.00004"),
        t_phl=Decimal("10e-9"),
        t_plh=Decimal("12e-9"),
        c_in=Decimal("5e-12"),
        r_out=Decimal("100"),
    ),
    "CMOS_5V": FamiliaLogica(
        nombre=_m("dl.cmos.t06"),
        vdd=Decimal("5.0"),
        v_il=Decimal("1.5"),
        v_ih=Decimal("3.5"),
        v_ol=Decimal("0.05"),
        v_oh=Decimal("4.95"),
        i_ol_max=Decimal("0.004"),
        i_oh_max=Decimal("0.004"),
        i_il_max=Decimal("0.000001"),
        i_ih_max=Decimal("0.000001"),
        t_phl=Decimal("8e-9"),
        t_plh=Decimal("8e-9"),
        c_in=Decimal("5e-12"),
        r_out=Decimal("200"),
    ),
    "LVCMOS_3V3": FamiliaLogica(
        nombre=_m("dl.cmos.t07"),
        vdd=Decimal("3.3"),
        v_il=Decimal("0.8"),
        v_ih=Decimal("2.0"),
        v_ol=Decimal("0.4"),
        v_oh=Decimal("2.4"),
        i_ol_max=Decimal("0.008"),
        i_oh_max=Decimal("0.008"),
        i_il_max=Decimal("0.000001"),
        i_ih_max=Decimal("0.000001"),
        t_phl=Decimal("4e-9"),
        t_plh=Decimal("4e-9"),
        c_in=Decimal("4e-12"),
        r_out=Decimal("150"),
    ),
}


@dataclass(frozen=True)
class MargenesRuido:
    familia: str
    nm_h: Decimal
    nm_l: Decimal
    valido: bool
    nota: str


@dataclass(frozen=True)
class CompatibilidadFamilias:
    emisor: str
    receptor: str
    compatible_tension: bool
    nm_h: Decimal
    nm_l: Decimal
    fanout_max_dc: int


@dataclass(frozen=True)
class PuntoVTC:
    vin: Decimal
    vout: Decimal
    region: str


@dataclass(frozen=True)
class ResultadoVTC:
    vdd: Decimal
    v_m: Decimal
    puntos: tuple[PuntoVTC, ...]
    nota: str


@dataclass(frozen=True)
class RedCMOS:
    """Redes pull-up (PMOS) y pull-down (NMOS) duales derivadas de una expresión."""

    pull_down: str
    pull_up: str
    requiere_inversor_salida: bool
    transistores_nmos: int
    transistores_pmos: int
    total_transistores: int


@dataclass(frozen=True)
class RetardoFanout:
    t_phl: Decimal
    t_plh: Decimal
    t_p: Decimal
    c_total: Decimal
    fanout: int


@dataclass(frozen=True)
class PotenciaCMOS:
    dinamica: Decimal
    estatica: Decimal
    cortocircuito: Decimal
    total: Decimal


@dataclass(frozen=True)
class PullUpResultado:
    r_min: Decimal
    r_max_dc: Decimal
    r_max_rc: Decimal | None
    r_max: Decimal
    factible: bool
    pasos: tuple[str, ...]


def margenes_ruido(fam: FamiliaLogica) -> MargenesRuido:
    """Calcula ``NM_H = V_OH - V_IH`` y ``NM_L = V_IL - V_OL``."""
    nm_h = fam.v_oh - fam.v_ih
    nm_l = fam.v_il - fam.v_ol
    return MargenesRuido(fam.nombre, nm_h, nm_l, nm_h > 0 and nm_l > 0, fam.nota)


def compatibilidad_familias(emisor: FamiliaLogica, receptor: FamiliaLogica) -> CompatibilidadFamilias:
    """Evalúa compatibilidad en tensión y fan-out máximo en continua entre dos familias."""
    nm_h = emisor.v_oh - receptor.v_ih
    nm_l = receptor.v_il - emisor.v_ol
    comp = nm_h >= 0 and nm_l >= 0
    fo_low = int(emisor.i_ol_max // receptor.i_il_max) if receptor.i_il_max > 0 else 10**6
    fo_high = int(emisor.i_oh_max // receptor.i_ih_max) if receptor.i_ih_max > 0 else 10**6
    return CompatibilidadFamilias(emisor.nombre, receptor.nombre, comp, nm_h, nm_l, min(fo_low, fo_high))


def curva_vtc_cmos(
    vdd: Decimal | str,
    vtn: Decimal | str,
    vtp_abs: Decimal | str,
    kn: Decimal | str = Decimal("1"),
    kp: Decimal | str = Decimal("1"),
    *,
    puntos: int = 21,
) -> ResultadoVTC:
    """Calcula la VTC analítica de un inversor CMOS (modelo cuadrático Shichman–Hodges).

    ``vtp_abs`` es ``|V_tp| > 0``. Devuelve el umbral de conmutación exacto ``V_M`` y la curva.
    """
    vdd_d = _dec(vdd, "vdd")
    vtn_d = _dec(vtn, "vtn")
    vtp_d = _dec(vtp_abs, "vtp_abs")
    kn_d = _dec(kn, "kn")
    kp_d = _dec(kp, "kp")
    if vdd_d <= 0 or vtn_d <= 0 or vtp_d <= 0 or kn_d <= 0 or kp_d <= 0:
        raise ValidationError(_m("dl.cmos.t08"))
    if vtn_d + vtp_d >= vdd_d:
        raise ValidationError("INVALID_CMOS: se requiere V_tn + |V_tp| < V_DD")
    if puntos < 5 or puntos > 201:
        raise ValidationError(_m("dl.cmos.t09"))

    r_sqrt = (kp_d / kn_d).sqrt()
    v_m = (vtn_d + r_sqrt * (vdd_d - vtp_d)) / (Decimal("1") + r_sqrt)

    curva: list[PuntoVTC] = []
    paso = vdd_d / Decimal(puntos - 1)
    for i in range(puntos):
        vin = vdd_d if i == puntos - 1 else paso * Decimal(i)
        if vin <= vtn_d:
            curva.append(PuntoVTC(vin, vdd_d, "corte_nmos"))
        elif vin >= vdd_d - vtp_d:
            curva.append(PuntoVTC(vin, Decimal("0"), "corte_pmos"))
        elif abs(vin - v_m) <= Decimal("1e-9"):
            curva.append(PuntoVTC(vin, v_m, "ambos_saturacion"))
        elif vin < v_m:
            # NMOS saturado, PMOS lineal:
            # (kn/2)(vin - vtn)^2 = kp * ((vdd - vin - vtp)(vdd - vout) - (vdd - vout)^2 / 2)
            # Sea u = vdd - vout > 0: u^2 - 2*(vdd - vin - vtp)*u + (kn/kp)*(vin - vtn)^2 = 0
            b = vdd_d - vin - vtp_d
            c = (kn_d / kp_d) * (vin - vtn_d) * (vin - vtn_d)
            disc = max(Decimal("0"), b * b - c)
            u = b - disc.sqrt()
            vout = max(Decimal("0"), min(vdd_d, vdd_d - u))
            curva.append(PuntoVTC(vin, vout, "nmos_sat_pmos_lin"))
        else:
            # NMOS lineal, PMOS saturado:
            # kn * ((vin - vtn)*vout - vout^2 / 2) = (kp/2)*(vdd - vin - vtp)^2
            # vout^2 - 2*(vin - vtn)*vout + (kp/kn)*(vdd - vin - vtp)^2 = 0
            b = vin - vtn_d
            c = (kp_d / kn_d) * (vdd_d - vin - vtp_d) * (vdd_d - vin - vtp_d)
            disc = max(Decimal("0"), b * b - c)
            vout = max(Decimal("0"), min(vdd_d, b - disc.sqrt()))
            curva.append(PuntoVTC(vin, vout, "nmos_lin_pmos_sat"))

    return ResultadoVTC(vdd_d, v_m, tuple(curva), NOTA_DIDACTICA)


def _red_dual(expr: BoolExpr) -> tuple[str, str, int]:
    """Construye (PDN, PUN, n_transistores_por_red) para una expresión positiva (F' = expr)."""
    if isinstance(expr, Var):
        return expr.name, expr.name, 1
    if isinstance(expr, Not) and isinstance(expr.arg, Var):
        nom = f"{expr.arg.name}'"
        return nom, nom, 1
    if isinstance(expr, And):
        partes = [_red_dual(ch) for ch in expr.args]
        pdn = " SERIE ".join(f"({p[0]})" if " " in p[0] else p[0] for p in partes)
        pun = " PARALELO ".join(f"({p[1]})" if " " in p[1] else p[1] for p in partes)
        return pdn, pun, sum(p[2] for p in partes)
    if isinstance(expr, Or):
        partes = [_red_dual(ch) for ch in expr.args]
        pdn = " PARALELO ".join(f"({p[0]})" if " " in p[0] else p[0] for p in partes)
        pun = " SERIE ".join(f"({p[1]})" if " " in p[1] else p[1] for p in partes)
        return pdn, pun, sum(p[2] for p in partes)
    raise ValidationError(_m("dl.cmos.t10", p0=repr(expr)))


def red_cmos_desde_expresion(expr: BoolExpr) -> RedCMOS:
    """Deriva las redes duales PDN (NMOS) y PUN (PMOS) y cuenta transistores.

    Si ``expr`` es ``Not(g)`` (puerta inversora CMOS nativa: NOT, NAND, NOR, AOI, OAI), no
    necesita inversor de salida. En caso contrario añade 1 inversor CMOS (+2 transistores).
    """
    if isinstance(expr, Const):
        raise ValidationError(_m("dl.cmos.t11"))
    if isinstance(expr, Not):
        pdn, pun, n = _red_dual(expr.arg)
        return RedCMOS(pdn, pun, False, n, n, 2 * n)
    pdn, pun, n = _red_dual(expr)
    return RedCMOS(pdn, pun, True, n + 1, n + 1, 2 * n + 2)


def retardo_y_fanout(
    fam: FamiliaLogica,
    fanout: int,
    c_cable: Decimal | str = Decimal("0"),
) -> RetardoFanout:
    """Modelo RC de primer orden: ``t_p = t_p0 + 0,69 * R_out * (fanout * C_in + C_cable)``."""
    if isinstance(fanout, bool) or fanout < 0:
        raise ValidationError(_m("dl.cmos.t12"))
    cc = _dec(c_cable, "c_cable")
    if cc < 0:
        raise ValidationError(_m("dl.cmos.t13"))
    c_tot = Decimal(fanout) * fam.c_in + cc
    delta = Decimal("0.69") * fam.r_out * c_tot
    t_phl = fam.t_phl + delta
    t_plh = fam.t_plh + delta
    t_p = (t_phl + t_plh) / Decimal("2")
    return RetardoFanout(t_phl, t_plh, t_p, c_tot, fanout)


def potencia_cmos(
    alpha: Decimal | str,
    c_load: Decimal | str,
    vdd: Decimal | str,
    freq_hz: Decimal | str,
    *,
    i_fuga: Decimal | str = Decimal("0"),
    p_cortocircuito: Decimal | str = Decimal("0"),
) -> PotenciaCMOS:
    """Potencia CMOS exacta: ``P_din = α · C · V² · f``, ``P_est = V · I_fuga``."""
    a = _dec(alpha, "alpha")
    c = _dec(c_load, "c_load")
    v = _dec(vdd, "vdd")
    f = _dec(freq_hz, "freq_hz")
    if_d = _dec(i_fuga, "i_fuga")
    p_sc = _dec(p_cortocircuito, "p_cortocircuito")
    if a < 0 or a > 1 or c < 0 or v < 0 or f < 0 or if_d < 0 or p_sc < 0:
        raise ValidationError(_m("dl.cmos.t14"))
    p_din = a * c * v * v * f
    p_est = v * if_d
    return PotenciaCMOS(p_din, p_est, p_sc, p_din + p_est + p_sc)


def dimensionar_pullup(
    vcc: Decimal | str,
    v_oh_min: Decimal | str,
    v_ol_max: Decimal | str,
    i_ol_max: Decimal | str,
    i_ih_total: Decimal | str,
    *,
    c_bus: Decimal | str = Decimal("0"),
    t_subida_max: Decimal | str | None = None,
) -> PullUpResultado:
    """Dimensiona la resistencia pull-up de una salida en colector/drenador abierto.

    - ``R_min = (V_CC - V_OL_max) / I_OL_max`` (no superar ``I_OL_max`` en estado bajo).
    - ``R_max_dc = (V_CC - V_OH_min) / I_IH_total`` (garantizar ``V_OH_min`` en estado alto).
    - ``R_max_rc = t_subida_max / (2,2 * C_bus)`` si se da ``t_subida_max`` y ``C_bus > 0``
      (tiempo de subida 10 %→90 % ≈ ``ln(9)·RC ≈ 2,1972·RC``).
    """
    vcc_d = _dec(vcc, "vcc")
    voh_d = _dec(v_oh_min, "v_oh_min")
    vol_d = _dec(v_ol_max, "v_ol_max")
    iol_d = _dec(i_ol_max, "i_ol_max")
    iih_d = _dec(i_ih_total, "i_ih_total")
    cb_d = _dec(c_bus, "c_bus")
    if vcc_d <= 0 or iol_d <= 0 or iih_d <= 0 or voh_d >= vcc_d or vol_d >= vcc_d or cb_d < 0:
        raise ValidationError(_m("dl.cmos.t15"))

    r_min = (vcc_d - vol_d) / iol_d
    r_max_dc = (vcc_d - voh_d) / iih_d
    r_max_rc: Decimal | None = None
    if t_subida_max is not None and cb_d > 0:
        ts_d = _dec(t_subida_max, "t_subida_max")
        if ts_d <= 0:
            raise ValidationError(_m("dl.cmos.t16"))
        # ln(9) ≈ 2.1972245773362196
        r_max_rc = ts_d / (Decimal("2.1972245773362196") * cb_d)
    r_max = min(r_max_dc, r_max_rc) if r_max_rc is not None else r_max_dc
    factible = r_min <= r_max
    pasos = (
        _m("dl.cmos.t17", p0=format(r_min, '.2f')),
        _m("dl.cmos.t18", p0=format(r_max_dc, '.2f')),
        _m("dl.cmos.t19", p0=str(f'{r_max_rc:.2f} Ω' if r_max_rc is not None else _m("dl.cmos.t21"))),
        _m("dl.cmos.t20", p0=format(r_min, '.2f'), p1=format(r_max, '.2f'), p2=str('OK' if factible else 'NO FACTIBLE')),
    )
    return PullUpResultado(r_min, r_max_dc, r_max_rc, r_max, factible, pasos)
