# SPDX-License-Identifier: MIT
"""Calculadoras digitales con voltios y corrientes: conectar dos familias lógicas y la resistencia de pull-up de una salida de drenador abierto."""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

from academic_core.application.digital_calc import Calc
from academic_core.application.logic_calcs_hardware import _number, _said
from academic_core.domain.digital import cmos
from academic_core.domain.digital.calc.comun import Resultado, error, verificar
from academic_core.errors import ValidationError

_GROUP = "Electrónica de las puertas"
_NAMES = {"TTL_5V": "TTL, 5 V", "CMOS_5V": "CMOS, 5 V", "LVCMOS_3V3": "LVCMOS, 3,3 V"}
_MOST = 10**6


def _dec(x: Fraction) -> Decimal:
    return Decimal(x.numerator) / Decimal(x.denominator)


def families(source, target, loads, cable) -> Resultado:
    a, b = cmos.FAMILIAS_LOGICAS[source], cmos.FAMILIAS_LOGICAS[target]
    if not 1 <= loads <= 1000:
        raise error("Puertas conectadas: de 1 a 1000")
    c = _number(cable, "Capacidad del cable")
    if c < 0:
        raise error("La capacidad del cable no puede ser negativa")
    r = cmos.compatibilidad_familias(a, b)
    total = loads * Fraction(b.c_in) + c / 10**12
    late = Fraction(69, 100) * Fraction(a.r_out) * total * 10**9
    fits = loads <= r.fanout_max_dc
    good = r.compatible_tension and fits
    bad = [t for t, ok in (("el 1 no llega", r.nm_h >= 0), ("el 0 no baja bastante", r.nm_l >= 0), ("son demasiadas puertas", fits)) if not ok]
    low, high = Fraction(a.i_ol_max) / Fraction(b.i_il_max), Fraction(a.i_oh_max) / Fraction(b.i_ih_max)
    out = Resultado("conexión de familias", "se pueden conectar" if good else "no se pueden conectar: " + " y ".join(bad), [
        f"margen a nivel alto = V_OH − V_IH = {_said(a.v_oh)} − {_said(b.v_ih)} = {_said(r.nm_h)} V",
        f"margen a nivel bajo = V_IL − V_OL = {_said(b.v_il)} − {_said(a.v_ol)} = {_said(r.nm_l)} V",
        f"a nivel bajo, I_OL/I_IL = {_said(a.i_ol_max * 1000)} mA / {_said(b.i_il_max * 1000)} mA: caben {int(low)}; a nivel alto, I_OH/I_IH = {_said(a.i_oh_max * 1000)} mA / {_said(b.i_ih_max * 1000)} mA: caben {int(high)}",
        f"retardo de más por la carga = 0,69·R_salida·C = 0,69·{_said(a.r_out)} Ω·{_said(total * 10**12)} pF = {_said(late)} ns"])
    out.datos.update(alto=r.nm_h, bajo=r.nm_l, fanout=r.fanout_max_dc, retardo=late, puertas=loads)
    out.avisos.append("Valores típicos de curso; mira la hoja de datos de tus piezas.")
    if Fraction(a.v_oh) > Fraction(b.vdd):
        out.avisos.append(f"La salida sube a {_said(a.v_oh)} V y la otra se alimenta a {_said(b.vdd)} V: solo vale si sus entradas lo toleran.")
    if source.startswith("TTL") and r.nm_h < 0:
        out.avisos.append("Se arregla con una resistencia de pull-up a la alimentación, o con una familia de entradas TTL (HCT).")
    n = r.fanout_max_dc
    fit = lambda k: k * Fraction(b.i_il_max) <= Fraction(a.i_ol_max) and k * Fraction(b.i_ih_max) <= Fraction(a.i_oh_max)  # noqa: E731
    return verificar(out, fit(n) and not fit(n + 1), f"la suma de corrientes: con {n} puertas no pasa del límite y con {n + 1}, sí")


def pull_up(vcc, voh, vol, iol, iih, cbus, rise) -> Resultado:
    v, high, low, i_low, i_high, c, t = (_number(x, n) for x, n in ((vcc, "Alimentación"), (voh, "V_OH mínima"), (vol, "V_OL máxima"), (iol, "I_OL máxima"), (iih, "Corriente de las entradas"), (cbus, "Capacidad"), (rise, "Tiempo de subida")))
    if not 0 <= low < high < v:
        raise error("Tiene que ser V_OL < V_OH < V_CC")
    if min(i_low, i_high, t) <= 0 or c < 0:
        raise error("Las corrientes y el tiempo tienen que ser mayores que cero")
    try:
        r = cmos.dimensionar_pullup(*(str(_dec(x)) for x in (v, high, low, i_low / 1000, i_high / 10**6)), c_bus=str(_dec(c / 10**12)), t_subida_max=str(_dec(t / 10**9)))
    except ValidationError as exc:
        raise error(str(exc).split(": ", 1)[-1]) from None
    ohms = lambda x: f"{_said(round(Fraction(x), 1))} Ω"  # noqa: E731
    out = Resultado("resistencia de pull-up", f"entre {ohms(r.r_min)} y {ohms(r.r_max)}" if r.factible else "ninguna vale", [
        f"con la salida a 0 no puede pasar más de I_OL: R mínima = (V_CC − V_OL)/I_OL = ({_said(v)} − {_said(low)}) V / {_said(i_low)} mA = {ohms(r.r_min)}",
        f"con la salida a 1 las entradas se llevan corriente: R máxima = (V_CC − V_OH)/I_IH = ({_said(v)} − {_said(high)}) V / {_said(i_high)} µA = {ohms(r.r_max_dc)}",
        f"del 10 al 90 % tarda 2,197·R·C: R máxima = {_said(t)} ns / (2,197·{_said(c)} pF) = {ohms(r.r_max_rc)}" if r.r_max_rc is not None else "sin capacidad, la subida no limita"])
    out.datos.update(minima=r.r_min, continua=r.r_max_dc, subida=r.r_max_rc)
    if not r.factible:
        out.avisos.append("Baja la capacidad, da más tiempo de subida o usa una salida que aguante más corriente.")
    top = Fraction(r.r_max_dc)
    back = abs((v - low) / Fraction(r.r_min) - i_low / 1000) < Fraction(1, 10**12) and abs(v - top * i_high / 10**6 - high) < Fraction(1, 10**9)
    return verificar(out, back, "poner cada resistencia y volver a hallar la corriente a nivel bajo y la tensión a nivel alto")


CALCS = (
    Calc("familias", "Conectar dos familias lógicas", _GROUP, (("source", "La que manda", "opcion", "TTL_5V", tuple(_NAMES.items())), ("target", "La que recibe", "opcion", "CMOS_5V", tuple(_NAMES.items())), ("loads", "Puertas conectadas", "entero", 4), ("cable", "Capacidad del cable (pF)", "texto", "10")), families),
    Calc("pullup", "Resistencia de pull-up", _GROUP, (("vcc", "Alimentación V_CC (V)", "texto", "5"), ("voh", "V_OH mínima (V)", "texto", "3,5"), ("vol", "V_OL máxima (V)", "texto", "0,4"), ("iol", "I_OL máxima (mA)", "texto", "4"), ("iih", "Corriente de todas las entradas (µA)", "texto", "20"),
         ("cbus", "Capacidad de la línea (pF)", "texto", "50"), ("rise", "Subida como mucho en (ns)", "texto", "300")), pull_up),
)

__all__ = ["CALCS", "families", "pull_up"]
