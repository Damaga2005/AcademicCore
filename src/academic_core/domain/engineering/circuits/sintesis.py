# SPDX-License-Identifier: MIT
"""CI-2 ola 6 (§5, síntesis): del Bode asintótico a H(s) compatible.

Lectura de pendientes (±20 dB/déc por polo/cero), esquinas donde cambia la
pendiente, ganancia con un punto de lectura y comprobación independiente
por fase (la magnitud sola no fija la fase: ceros de fase no mínima o
polos complejos comparten módulo). H(s) no es única y se dice: se dan las
equivalentes y qué significa «compatible». El sketch de circuito propone
etapas RC desacopladas con la hipótesis escrita (efecto de carga, F13-14).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.engineering.circuits.bode import (
    Esquina, FormaBode, fase_asintotica, magnitud_asintotica, magnitud_real,
)
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.circuits.pasos import Traza


@dataclass
class Lectura:
    """Un tramo plano del Bode de magnitud: (w_ini, pendiente_dB_dec)."""

    w_ini: Fraction
    pendiente: int  # múltiplo de 20 (±20, ±40, ...)


@dataclass
class HsCompatible:
    forma: FormaBode
    nota: str = ""  # ambigüedad declarada (fase no mínima, complejo...)


def sintesis_inversa(esquinas: list[tuple[Fraction, int]],
                    w_ref: Fraction, mag_ref_db,
                    fase_ref: Decimal | None = None,
                    traza: Traza | None = None) -> HsCompatible:
    """De [(ω, Δpendiente)] + un punto de lectura a H(s).

    Cada Δpendiente = ±20·n dB/déc es un polo/cero de orden n (el signo lo
    decide la fase si se da; sin fase se supone fase mínima). K sale del
    punto de lectura sobre la asintótica. Después se comprueba que la fase
    de H coincide (si no, se propone polo complejo o cero SPD).
    """
    if not esquinas:
        raise EntradaInvalida("sin esquinas no hay H(s) que leer")
    ceros, polos = [], []
    for w, delta in esquinas:
        if w <= 0:
            raise EntradaInvalida("esquinas con ω > 0")
        if delta % 20 != 0 or delta == 0:
            raise EntradaInvalida(
                f"Δpendiente {delta}: múltiplo de ±20 dB/déc")
        n = abs(delta) // 20
        (ceros if delta > 0 else polos).append((w, n))
        if traza is not None:
            traza.anade("FORMULATE", "SINTESIS",
                        f"esquina en {w}: {'cero' if delta > 0 else 'polo'} "
                        f"de orden {n}",
                        motivo="cada cambio de ±20 dB/déc es un polo o cero")
    # K por el punto de lectura: se prueba K y se ajusta al nivel
    k_cand = Fraction(1)
    h0 = FormaBode(k_cand,
                   tuple(Esquina(w, n, True) for w, n in ceros)
                   + tuple(Esquina(w, n, False) for w, n in polos))
    nivel = magnitud_asintotica(h0, w_ref)
    diff_db = Decimal(str(mag_ref_db)) - nivel
    k_cand = _por_db(diff_db)
    h = FormaBode(k_cand,
                  tuple(Esquina(w, n, True) for w, n in ceros)
                  + tuple(Esquina(w, n, False) for w, n in polos))
    nota = ("fase mínima supuesta (sin dato de fase); un cero SPD o un "
            "polo complejo darían el mismo módulo")
    if fase_ref is not None:
        f_h = fase_asintotica(h, w_ref)
        if abs(f_h - fase_ref) > Decimal(15):
            nota = (f"la fase de H ({f_h:.1f}°) no coincide con la del "
                    f"diagrama ({fase_ref}°): probar polo complejo o cero "
                    f"de fase no mínima")
            if traza is not None:
                traza.anade("CHECK_ASSUMPTION", "SINTESIS",
                            "fase incompatible con fase mínima",
                            despues=nota)
    if traza is not None:
        traza.anade("SOLVE", "SINTESIS", "H(s) compatible",
                    despues=_a_cadena(h),
                    motivo=f"K ajustada en {w_ref} con {mag_ref_db} dB; "
                           f"{nota}")
    return HsCompatible(h, nota)


def _por_db(db: Decimal) -> Fraction:
    """10^(db/20): exacto en múltiplos de 20 dB; si no, racional 1e-12."""
    from decimal import localcontext
    pot = db / 20
    if pot == int(pot):
        return Fraction(10) ** int(pot)
    with localcontext() as ctx:
        ctx.prec = 28
        v = Decimal(10) ** pot
    redondeo = (v * 10 ** 12).to_integral_value() / 10 ** 12
    return Fraction(redondeo)


def _a_cadena(h: FormaBode) -> str:
    partes = [f"{h.k}"]
    if h.integradores:
        partes.append(f"s^({h.integradores})")
    for e in h.esquinas:
        op = "·(1+s/" + str(e.w) + ")" if e.cero else "/(1+s/" + str(e.w) + ")"
        partes.append(op if e.orden == 1 else f"({op})^{e.orden}")
    return "".join(partes)


def sketch_rc(h: HsCompatible, traza: Traza | None = None) -> list[str]:
    """Etapas RC desacopladas por polo/cero real (hipótesis escrita).

    Cada polo real → paso-bajo RC; cada cero real → paso-alto CR; la
    ganancia, a un buffer. Sin valores hasta CI-8 (series E): esto es el
    «diseña un circuito (sin valores)» de los parciales.
    """
    etapas = []
    for e in h.forma.esquinas:
        if e.q is not None or e.orden > 1:
            etapas.append(f"orden {e.orden} en {e.w}: biquad activo (CI-9)")
            continue
        etapas.append(
            f"{'cero' if e.cero else 'polo'} en {e.w}: "
            f"{'CR serie' if e.cero else 'RC a masa'} + buffer")
    etapas.append("hipótesis: etapas desacopladas (sin efecto de carga; "
                  "con carga, recalcular por MNA)")
    if traza is not None:
        traza.anade("SOLVE", "SINTESIS", "sketch de etapas",
                    despues="; ".join(etapas),
                    motivo="un polo/cero real es un RC de primer orden")
    return etapas


__all__ = ["Lectura", "HsCompatible", "sintesis_inversa", "sketch_rc"]
