# SPDX-License-Identifier: MIT
"""MOSFET de nivel 1 a partir de los datos de un enunciado.

Los enunciados dan el transistor como ``μ·C_ox`` y ``W/L``, o como ``μ``, ``t_ox`` (y ``ε_ox``),
``W`` y ``L``; el modelo del solucionador (``mna.mosfet``) pide ``Kp`` en A/V². Este constructor hace
esa cuenta en el motor (``Kp = μ·C_ox·W/L``, ``C_ox = ε_ox/t_ox``) y devuelve el ``Component`` listo
para ``Circuit.add``, de modo que la prueba solo transcribe datos.

``vt`` admite el signo del enunciado (``-1 V`` para un PMOS de acumulación): el modelo guarda el
umbral normalizado a la polaridad. Un transistor de vaciamiento (2026-12-08) se pide con
``vaciamiento=True`` y queda con umbral ``−|vt|``. Un NMOS con ``vt`` negativo sin
``vaciamiento=True`` se rechaza: antes se tomaba el módulo y daba en silencio uno de acumulación.
"""

from __future__ import annotations

from decimal import Decimal

from academic_core.domain.circuits.circuit import Component
from academic_core.domain.circuits.circuits.calc_dispositivos import _num, _q
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida, con_precision
from academic_core.domain.circuits.circuits.semiconductores import _leer
from academic_core.domain.circuits.units import Quantity, Unit, parse_unit

_KP_DIM = (-2, -4, 6, 3, 0, 0, 0)
_LAM_DIM = (-1, -2, 3, 1, 0, 0, 0)
_DIMLESS = (0, 0, 0, 0, 0, 0, 0)


def kp_de_datos(*, kp: str | None = None, mu_cox: str | None = None, w_l: str | None = None,
                mu: str | None = None, cox: str | None = None, tox: str | None = None,
                eps_ox: str | None = None, w: str | None = None, l: str | None = None) -> Decimal:
    """``Kp`` (A/V²) de una de las formas del enunciado; rechaza datos incompletos o mezclados."""
    if kp is not None:
        if any(x is not None for x in (mu_cox, mu, cox, tox, w, l)):
            raise EntradaInvalida("o Kp o los datos de proceso, no los dos")
        valor = _leer(kp, "transconductancia", "Kp")
    else:
        with con_precision():
            if mu_cox is not None:
                k = _leer(mu_cox, "transconductancia", "μ·C_ox")
            else:
                if mu is None:
                    raise EntradaInvalida("falta Kp, μ·C_ox o μ")
                if cox is not None:
                    c = _leer(cox, "capacidad_area", "C_ox")
                elif tox is not None and eps_ox is not None:
                    c = _leer(eps_ox, "permitividad", "ε_ox") / _leer(tox, "longitud", "t_ox")
                else:
                    raise EntradaInvalida("falta C_ox (o t_ox y ε_ox)")
                k = _leer(mu, "movilidad", "μ") * c
            if w_l is not None:
                if w is not None or l is not None:
                    raise EntradaInvalida("o W/L o W y L, no los dos")
                rel = _num(w_l, "W/L")
            elif w is not None and l is not None:
                rel = _leer(w, "longitud", "W") / _leer(l, "longitud", "L")
            else:
                raise EntradaInvalida("falta W/L (o W y L)")
            valor = k * rel
    if valor <= 0:
        raise EntradaInvalida("Kp debe ser > 0")
    return valor


def componente_mos(ref: str, drenador: str, puerta: str, fuente: str, cuerpo: str | None = None, *,
                   polaridad: str = "NMOS", vt: str, lam: str = "0", gamma: str = "0",
                   phi: str = "0.6 V", vaciamiento: bool = False, **datos) -> Component:
    """``Component`` ``M`` de nivel 1; ``datos`` son los de :func:`kp_de_datos`.

    ``cuerpo`` por defecto es la fuente (sin efecto cuerpo, lo usual en los enunciados).
    """
    pol = polaridad.strip().upper()
    if pol not in ("NMOS", "PMOS"):
        raise EntradaInvalida("polaridad: NMOS o PMOS")
    kp = kp_de_datos(**datos)
    vt_dado = _q(vt, "V", "Vt")
    if pol == "NMOS" and vt_dado < 0 and not vaciamiento:
        raise EntradaInvalida("un NMOS con Vt < 0 es de vaciamiento: pásalo con vaciamiento=True")
    vto = abs(vt_dado)
    lam_v = _num(lam, "λ")
    gam = _num(gamma, "γ")
    if vto <= 0 or lam_v < 0 or gam < 0:
        raise EntradaInvalida("|Vt| > 0, λ ≥ 0 y γ ≥ 0")
    if vaciamiento:
        vto = -vto
    return Component(ref, "M", None,
                     {"D": drenador, "G": puerta, "S": fuente, "B": cuerpo or fuente},
                     parameters={
                         "polarity": pol,
                         "Kp": Quantity(kp, Unit("A/V2", "A", "", _KP_DIM, Decimal(1))),
                         "Vto": Quantity(vto, parse_unit("V")),
                         "Lambda": Quantity(lam_v, Unit("1/V", "V", "", _LAM_DIM, Decimal(1))),
                         "Phi": Quantity(_q(phi, "V", "Φ"), parse_unit("V")),
                         "Gamma": Quantity(gam, Unit("1", "1", "", _DIMLESS, Decimal(1)))})


__all__ = ["componente_mos", "kp_de_datos"]
