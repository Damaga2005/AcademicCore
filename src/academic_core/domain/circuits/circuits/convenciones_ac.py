# SPDX-License-Identifier: MIT
"""Conversión explícita de convenciones RMS / pico / pico a pico y fase en alterna (C-04).

* ``calc_convencion_rms_pico``: operación propia para convertir amplitudes entre
  ``pico``, ``rms`` (eficaz), ``pico_a_pico``, ``medio_rectificado`` y niveles
  ``dbv`` / ``dbu`` / ``dbm`` (para tensión), según la forma de onda (senoidal,
  cuadrada, triangular, diente de sierra o pulsos con ciclo de trabajo D), más
  conversión explícita de convención fasorial (``cos`` ↔ ``sin`` y ``e+jwt`` ↔ ``e-jwt``).

Segundo camino independiente: conversión de ida y vuelta (destino → origen) y
comprobación del factor de cresta ``k_c = V_p / V_rms``.
"""

from __future__ import annotations

from decimal import Decimal

from academic_core.domain.circuits.circuits.calc_dispositivos import _num
from academic_core.domain.circuits.circuits.calculadoras import (
    CALC, Calculadora, _res, registra,
)
from academic_core.domain.circuits.circuits.contrato import (
    EntradaInvalida, Traza, con_precision,
)
from academic_core.domain.circuits.circuits.etapas import _cerca
from academic_core.domain.circuits.math.trig import decimal_pi, decimal_sqrt

_V_DBU_REF = Decimal("0.77459666924148337703585307995647992216658434105832")  # sqrt(0.6) V (1 mW en 600 Ω)

_ALIAS_CONV = {
    "pico": "pico",
    "peak": "pico",
    "amplitud": "pico",
    "rms": "rms",
    "eficaz": "rms",
    "pico_a_pico": "pico_a_pico",
    "pp": "pico_a_pico",
    "vpp": "pico_a_pico",
    "medio_rectificado": "medio_rectificado",
    "medio": "medio_rectificado",
    "dbv": "dbv",
    "dbu": "dbu",
    "dbm": "dbm",
}

_ALIAS_FORMA = {
    "senoidal": "senoidal",
    "seno": "senoidal",
    "cuadrada": "cuadrada",
    "triangular": "triangular",
    "diente_sierra": "triangular",
    "pulsos": "pulsos",
    "pwm": "pulsos",
}

registra(Calculadora(
    "CI-CALC-convencion-rms-pico", "alterna",
    "Conversión de convenciones RMS / pico / pico a pico y fase fasorial",
    (("valor", "V|A|dB"), ("origen", "pico|rms|pico_a_pico|medio_rectificado|dbv|dbu|dbm"),
     ("destino", "pico|rms|pico_a_pico|medio_rectificado|dbv|dbu|dbm"),
     ("forma", "senoidal|cuadrada|triangular|pulsos")),
    ("valor_convertido", "pico", "rms", "pico_a_pico", "medio_rectificado",
     "factor_cresta", "factor_forma", "fase_destino_deg"),
    "V_rms = V_p / k_c (k_c = √2 senoidal, 1 cuadrada, √3 triangular, 1/√D pulsos); "
    "cos(ωt+φ) = sin(ωt+φ+90°); e^{+jωt} ↔ e^{−jωt} conjuga φ → −φ",
    "ondas periódicas sin componente continua (salvo pulsos unipolares 0..V_p); "
    "dBm/dBV/dBu aplican solo a tensión (unidad='V')",
    "conversión inversa destino → origen e identidad del factor de cresta k_c = pico/rms", "AC"))


def _factores_forma(forma: str, duty: Decimal | None) -> tuple[Decimal, Decimal, Decimal]:
    """Devuelve (k_cresta = pico/rms, k_pico_a_medio = pico/medio_rect, factor_pp = pp/pico)."""
    if forma == "senoidal":
        pi = decimal_pi()
        return decimal_sqrt(Decimal(2)), pi / Decimal(2), Decimal(2)
    if forma == "cuadrada":
        return Decimal(1), Decimal(1), Decimal(2)
    if forma == "triangular":
        return decimal_sqrt(Decimal(3)), Decimal(2), Decimal(2)
    if forma == "pulsos":
        if duty is None or duty <= 0 or duty > 1:
            raise EntradaInvalida("forma='pulsos' requiere duty en (0, 1]")
        return Decimal(1) / decimal_sqrt(duty), Decimal(1) / duty, Decimal(1)
    raise EntradaInvalida(f"forma «{forma}» no reconocida")


def _a_rms(val: Decimal, conv: str, kc: Decimal, km: Decimal, kpp: Decimal,
           r_ref: Decimal, unidad: str) -> Decimal:
    if conv in ("dbv", "dbu", "dbm") and unidad.upper() != "V":
        raise EntradaInvalida(f"la convención {conv} solo aplica a tensión (unidad='V')")
    if conv not in ("dbv", "dbu", "dbm") and val < 0:
        raise EntradaInvalida(f"la magnitud en convención «{conv}» debe ser ≥ 0")
    if conv == "rms":
        return val
    if conv == "pico":
        return val / kc
    if conv == "pico_a_pico":
        return (val / kpp) / kc
    if conv == "medio_rectificado":
        return (val * km) / kc
    if conv == "dbv":
        return Decimal(10) ** (val / Decimal(20))
    if conv == "dbu":
        return _V_DBU_REF * (Decimal(10) ** (val / Decimal(20)))
    if conv == "dbm":
        # P = 10^(dBm/10) mW = 1e-3 * 10^(dBm/10) W -> V_rms = sqrt(P * R_ref)
        p_w = Decimal("1e-3") * (Decimal(10) ** (val / Decimal(10)))
        return decimal_sqrt(p_w * r_ref)
    raise EntradaInvalida(f"convención «{conv}» no reconocida")


def _desde_rms(rms: Decimal, conv: str, kc: Decimal, km: Decimal, kpp: Decimal,
               r_ref: Decimal, unidad: str) -> Decimal:
    if conv in ("dbv", "dbu", "dbm"):
        if unidad.upper() != "V":
            raise EntradaInvalida(f"la convención {conv} solo aplica a tensión (unidad='V')")
        if rms <= 0:
            raise EntradaInvalida(f"no se puede convertir a {conv} una magnitud nula")
    if conv == "rms":
        return rms
    if conv == "pico":
        return rms * kc
    if conv == "pico_a_pico":
        return rms * kc * kpp
    if conv == "medio_rectificado":
        return (rms * kc) / km
    if conv == "dbv":
        return Decimal(20) * rms.log10()
    if conv == "dbu":
        return Decimal(20) * (rms / _V_DBU_REF).log10()
    if conv == "dbm":
        p_mw = (rms * rms / r_ref) * Decimal(1000)
        return Decimal(10) * p_mw.log10()
    raise EntradaInvalida(f"convención «{conv}» no reconocida")


def calc_convencion_rms_pico(
    valor: str,
    origen: str,
    destino: str,
    forma: str = "senoidal",
    unidad: str = "V",
    r_ref: str = "50",
    duty: str | None = None,
    fase_deg: str | None = None,
    referencia_origen: str = "cos",
    referencia_destino: str | None = None,
    tiempo_origen: str = "e+jwt",
    tiempo_destino: str | None = None,
):
    """Convierte una magnitud entre convenciones de amplitud (RMS/pico/pp/dB) y de fase fasorial."""
    calc = CALC["CI-CALC-convencion-rms-pico"]
    orig = _ALIAS_CONV.get(str(origen).strip().lower())
    dest = _ALIAS_CONV.get(str(destino).strip().lower())
    if orig is None or dest is None:
        raise EntradaInvalida(
            f"convención desconocida (origen={origen!r}, destino={destino!r}); "
            "usa pico, rms, pico_a_pico, medio_rectificado, dbv, dbu o dbm"
        )
    frm = _ALIAS_FORMA.get(str(forma).strip().lower())
    if frm is None:
        raise EntradaInvalida(f"forma «{forma}» no reconocida; usa senoidal, cuadrada, triangular o pulsos")

    val_in = _num(valor, "valor")
    r_val = _num(r_ref, "r_ref")
    if r_val <= 0:
        raise EntradaInvalida("r_ref debe ser > 0")
    d_val = _num(duty, "duty") if duty is not None else None

    tr = Traza()
    with con_precision():
        kc, km, kpp = _factores_forma(frm, d_val)
        rms = _a_rms(val_in, orig, kc, km, kpp, r_val, unidad)
        pico = rms * kc
        pp = pico * kpp
        medio = pico / km
        ff = km / kc          # eficaz / media rectificada: 1,11 en el seno
        val_out = _desde_rms(rms, dest, kc, km, kpp, r_val, unidad)

        tr.anade(
            "a_rms", f"Normalizar {valor} ({orig}) a valor eficaz ({frm}, k_c = {kc})",
            despues=f"rms = {rms} {unidad}, pico = {pico} {unidad}, pp = {pp} {unidad}",
            motivo="el valor eficaz (RMS) actúa como representación canónica independiente de la convención",
        )
        tr.anade(
            "a_destino", f"Convertir RMS → {dest}",
            despues=f"valor_convertido = {val_out}",
            motivo="aplicación directa de la relación entre RMS y la convención destino",
        )

        # Conversión opcional de fase fasorial
        fase_out = None
        if fase_deg is not None:
            f_in = _num(fase_deg, "fase_deg")
            ro = str(referencia_origen).strip().lower()
            rd = str(referencia_destino or ro).strip().lower()
            to = str(tiempo_origen).strip().lower()
            td = str(tiempo_destino or to).strip().lower()
            if ro not in ("cos", "sin") or rd not in ("cos", "sin"):
                raise EntradaInvalida("referencia_origen/destino deben ser 'cos' o 'sin'")
            if to not in ("e+jwt", "e-jwt") or td not in ("e+jwt", "e-jwt"):
                raise EntradaInvalida("tiempo_origen/destino deben ser 'e+jwt' o 'e-jwt'")
            fase_out = f_in
            if ro == "cos" and rd == "sin":
                fase_out = fase_out + Decimal(90)
            elif ro == "sin" and rd == "cos":
                fase_out = fase_out - Decimal(90)
            if to != td:
                fase_out = -fase_out
            # Normalizar a (-180, 180]
            if abs(fase_out) > Decimal("1e12"):
                raise EntradaInvalida("fase_deg está fuera de rango")
            fase_out %= Decimal(360)
            if fase_out > Decimal(180):
                fase_out -= Decimal(360)
            elif fase_out <= Decimal(-180):
                fase_out += Decimal(360)
            tr.anade(
                "fase", f"Convertir fase {f_in}° ({ro}, {to}) → ({rd}, {td})",
                despues=f"fase_destino = {fase_out}°",
                motivo="cos(ωt+φ) = sin(ωt+φ+90°) y el cambio e^{+jωt} ↔ e^{−jωt} conjuga el fasor",
            )

    # Segundo camino independiente: ida y vuelta destino → origen + identidad k_c = pico / rms
    with con_precision():
        rms_vuelta = _a_rms(val_out, dest, kc, km, kpp, r_val, unidad)
        in_vuelta = _desde_rms(rms_vuelta, orig, kc, km, kpp, r_val, unidad)
        ok_rt = _cerca(in_vuelta, val_in, Decimal("1e-20"))
        ok_kc = _cerca(pico / rms, kc, Decimal("1e-25")) if rms > 0 else (pico == 0)
        ok = ok_rt and ok_kc
        detalle = f"ida y vuelta {dest}→{orig} ok={ok_rt}; k_c=pico/rms ok={ok_kc}"

    out_dict = {
        "origen": orig,
        "destino": dest,
        "forma": frm,
        "valor_convertido": val_out,
        "pico": pico,
        "rms": rms,
        "pico_a_pico": pp,
        "medio_rectificado": medio,
        "factor_cresta": kc,
        "factor_forma": ff,
        "fase_destino_deg": fase_out,
    }
    return _res(
        calc,
        f"{orig} → {dest} ({frm})",
        out_dict,
        f"{val_in} ({orig}) → {val_out} ({dest})",
        tr,
        ok,
        detalle,
        unidades=dest if dest in ("dbv", "dbu", "dbm") else unidad,
        conv=(("origen", orig), ("destino", dest), ("forma", frm)),
    )


__all__ = ["calc_convencion_rms_pico"]
