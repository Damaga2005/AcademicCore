# SPDX-License-Identifier: MIT
"""DL-15 (§22.3-F): análisis de temporización síncrona, holguras, reset y sincronizadores.

Todos los cálculos emplean :class:`decimal.Decimal` (sin ``float``).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.errors import ValidationError

from academic_core.domain.digital.mensajes import m as _m, registrar

TEXTOS = {
    'dl.tmp_avz.t01': 'INVALID_TIMING: {p0} no puede ser booleano',
    'dl.tmp_avz.t02': 'INVALID_TIMING: {p0} inválido: {p1}',
    'dl.tmp_avz.t03': 'INVALID_TIMING: {p0} debe ser finito',
    'dl.tmp_avz.t04': 'INVALID_TIMING: tiempos negativos o incoherentes (min > max)',
    'dl.tmp_avz.t05': 'Violación de setup: holgura = {p0} (T_min = {p1} > T = {p2})',
    'dl.tmp_avz.t06': 'Violación de hold: holgura = {p0} (t_cq_min + t_log_min < t_h + |t_skew|)',
    'dl.tmp_avz.t07': 'INVALID_TIMING: parámetros inválidos',
    'dl.tmp_avz.t08': 'INVALID_TIMING: t_recovery y t_removal deben ser >= 0',
    'dl.tmp_avz.t09': 'Violación de recovery: holgura = {p0}',
    'dl.tmp_avz.t10': 'Violación de removal: holgura = {p0}',
    'dl.tmp_avz.t11': 'INVALID_TIMING: parámetros de sincronizador inválidos',
}
registrar(TEXTOS)



def _dec(val: Decimal | int | str, nombre: str) -> Decimal:
    if isinstance(val, bool):
        raise ValidationError(_m("dl.tmp_avz.t01", p0=str(nombre)))
    try:
        d = val if isinstance(val, Decimal) else Decimal(str(val))
    except Exception as exc:
        raise ValidationError(_m("dl.tmp_avz.t02", p0=str(nombre), p1=repr(val))) from exc
    if not d.is_finite():
        raise ValidationError(_m("dl.tmp_avz.t03", p0=str(nombre)))
    return d


@dataclass(frozen=True)
class AnalisisCaminoSincrono:
    """Holguras de setup/hold, periodo mínimo y frecuencia máxima de un camino registro→registro."""

    periodo: Decimal
    t_min: Decimal
    f_max: Decimal
    holgura_setup: Decimal
    holgura_hold: Decimal
    setup_ok: bool
    hold_ok: bool
    violaciones: tuple[str, ...]


@dataclass(frozen=True)
class AnalisisResetAsincrono:
    """Comprobación de tiempos de recuperación (recovery) y eliminación (removal) de reset."""

    holgura_recovery: Decimal
    holgura_removal: Decimal
    recovery_ok: bool
    removal_ok: bool
    violaciones: tuple[str, ...]


@dataclass(frozen=True)
class AnalisisSincronizador:
    """Sincronizador de dos etapas: latencia y margen de resolución de metaestabilidad."""

    etapas: int
    latencia_min_ciclos: int
    latencia_max_ciclos: int
    t_resolucion: Decimal
    exponente_mtbf: Decimal
    seguro_didactico: bool


def analizar_camino_sincrono(
    t_periodo: Decimal | str,
    t_cq_min: Decimal | str,
    t_cq_max: Decimal | str,
    t_log_min: Decimal | str,
    t_log_max: Decimal | str,
    t_su: Decimal | str,
    t_h: Decimal | str,
    t_skew: Decimal | str = Decimal("0"),
) -> AnalisisCaminoSincrono:
    """Analiza un camino síncrono registro→lógica→registro en unidades homogéneas (p. ej. ns).

    Convenio de ``t_skew``: sesgo positivo ``t_clk_captura - t_clk_lanzamiento`` (el reloj llega
    más tarde al biestable receptor; ayuda al setup o perjudica según signo). Para el caso
    conservador de la fórmula de §22.3-F con magnitud de sesgo ``|t_skew|``:
    - ``T_min = t_cq_max + t_log_max + t_su + |t_skew|``
    - ``holgura_setup = T_periodo - T_min``
    - ``holgura_hold = t_cq_min + t_log_min - t_h - |t_skew|``
    """
    tp = _dec(t_periodo, "t_periodo")
    cq_min = _dec(t_cq_min, "t_cq_min")
    cq_max = _dec(t_cq_max, "t_cq_max")
    lg_min = _dec(t_log_min, "t_log_min")
    lg_max = _dec(t_log_max, "t_log_max")
    su = _dec(t_su, "t_su")
    h = _dec(t_h, "t_h")
    sk = abs(_dec(t_skew, "t_skew"))

    if tp <= 0 or cq_min < 0 or cq_max < cq_min or lg_min < 0 or lg_max < lg_min or su < 0 or h < 0:
        raise ValidationError(_m("dl.tmp_avz.t04"))

    t_min = cq_max + lg_max + su + sk
    f_max = Decimal("1") / t_min if t_min > 0 else Decimal("0")
    h_setup = tp - t_min
    h_hold = (cq_min + lg_min) - (h + sk)
    viol: list[str] = []
    if h_setup < 0:
        viol.append(_m("dl.tmp_avz.t05", p0=str(h_setup), p1=str(t_min), p2=str(tp)))
    if h_hold < 0:
        viol.append(_m("dl.tmp_avz.t06", p0=str(h_hold)))
    return AnalisisCaminoSincrono(
        periodo=tp,
        t_min=t_min,
        f_max=f_max,
        holgura_setup=h_setup,
        holgura_hold=h_hold,
        setup_ok=h_setup >= 0,
        hold_ok=h_hold >= 0,
        violaciones=tuple(viol),
    )


def logica_maxima_para_periodo(
    t_periodo: Decimal | str,
    t_cq_max: Decimal | str,
    t_su: Decimal | str,
    t_skew: Decimal | str = Decimal("0"),
) -> Decimal:
    """Ejercicio inverso (§22.3-F): dado el periodo ``T``, ¿cuánto retardo lógico cabe?"""
    tp = _dec(t_periodo, "t_periodo")
    cq = _dec(t_cq_max, "t_cq_max")
    su = _dec(t_su, "t_su")
    sk = abs(_dec(t_skew, "t_skew"))
    if tp <= 0 or cq < 0 or su < 0:
        raise ValidationError(_m("dl.tmp_avz.t07"))
    return tp - cq - su - sk


def analizar_reset_asincrono(
    t_recovery: Decimal | str,
    t_removal: Decimal | str,
    t_desactivacion_antes_flanco: Decimal | str,
    t_desactivacion_despues_flanco: Decimal | str,
) -> AnalisisResetAsincrono:
    """Evalúa holguras de recovery y removal en la desactivación de un reset asíncrono."""
    rec = _dec(t_recovery, "t_recovery")
    rem = _dec(t_removal, "t_removal")
    antes = _dec(t_desactivacion_antes_flanco, "t_desactivacion_antes_flanco")
    despues = _dec(t_desactivacion_despues_flanco, "t_desactivacion_despues_flanco")
    if rec < 0 or rem < 0:
        raise ValidationError(_m("dl.tmp_avz.t08"))
    h_rec = antes - rec
    h_rem = despues - rem
    viol: list[str] = []
    if h_rec < 0:
        viol.append(_m("dl.tmp_avz.t09", p0=str(h_rec)))
    if h_rem < 0:
        viol.append(_m("dl.tmp_avz.t10", p0=str(h_rem)))
    return AnalisisResetAsincrono(h_rec, h_rem, h_rec >= 0, h_rem >= 0, tuple(viol))


def sincronizador_dos_etapas(
    t_periodo: Decimal | str,
    t_cq: Decimal | str,
    t_su: Decimal | str,
    tau: Decimal | str,
    *,
    etapas: int = 2,
) -> AnalisisSincronizador:
    """Calcula el tiempo de resolución ``t_res = T - t_cq - t_su`` y el exponente ``t_res / τ``."""
    tp = _dec(t_periodo, "t_periodo")
    cq = _dec(t_cq, "t_cq")
    su = _dec(t_su, "t_su")
    tau_d = _dec(tau, "tau")
    if etapas < 2 or tp <= 0 or cq < 0 or su < 0 or tau_d <= 0:
        raise ValidationError(_m("dl.tmp_avz.t11"))
    t_res = tp - cq - su
    expo = (t_res * Decimal(etapas - 1)) / tau_d
    return AnalisisSincronizador(
        etapas=etapas,
        latencia_min_ciclos=etapas,
        latencia_max_ciclos=etapas + 1,
        t_resolucion=t_res,
        exponente_mtbf=expo,
        seguro_didactico=expo >= Decimal("10"),
    )
