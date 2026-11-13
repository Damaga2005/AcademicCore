# SPDX-License-Identifier: MIT
"""CI-7 ola 31 (§8.9.1, «Espectro»: dB/lin, V/√Hz, armónicos, THD).

El analizador de espectro solo enseñaba dB. Aquí se pasan los puntos de un
``Espectro`` (amplitud de pico en dB re 1 unidad, ``CONVENCION_ESPECTRO``) a:

* ``"dB"``: sin cambio.
* ``"lineal"``: amplitud de pico ``A = 10^(dB/20)`` (en la unidad de la onda).
* ``"densidad"``: densidad espectral de amplitud ``A_rms/√RBW`` (unidad/√Hz),
  con ``A_rms = A/√2`` en los bins de alterna y ``A_rms = A`` en continua y en
  Nyquist (allí la convención ya da el valor sin el factor 2). ``RBW`` es el
  del propio espectro (``ENBW·Δf``).

**Límite declarado**: la densidad solo describe bien una señal de banda ancha
(ruido). Para un tono, ``A_rms/√RBW`` depende del RBW (de N y de la ventana): el
número cambia si cambia la resolución, y la vista lo dice.

Las amplitudes del espectro vienen en ``float`` (lo declara ``Espectro``); aquí
se convierten con ``Decimal`` a 50 cifras para no añadir error.

También se marcan los **armónicos** ``k·f0`` con la amplitud que da
``simulacion.thd`` (proyección de Fourier con ciclos enteros), en la misma
escala que la gráfica.
"""

from __future__ import annotations

from decimal import Decimal, localcontext

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

ESCALAS = ("dB", "lineal", "densidad")
_PRECISION = 50


def unidad_de(escala: str, unidad: str = "V") -> str:
    """El rótulo del eje vertical en esa escala."""
    return {"dB": f"dB re 1 {unidad}", "lineal": f"{unidad} (pico)",
            "densidad": f"{unidad}/√Hz"}[_valida(escala)]


def _valida(escala: str) -> str:
    if escala not in ESCALAS:
        raise EntradaInvalida(f"escala {escala!r}: use {', '.join(ESCALAS)}")
    return escala


def amplitud_desde_db(db) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = _PRECISION
        return Decimal(10) ** (Decimal(str(db)) / Decimal(20))


def en_escala(valor_pico: Decimal, escala: str, *, rbw=None, factor_rms=None) -> Decimal:
    """Una amplitud de pico (lineal) en la escala pedida."""
    _valida(escala)
    with localcontext() as ctx:
        ctx.prec = _PRECISION
        if escala == "lineal":
            return valor_pico
        if escala == "dB":
            if valor_pico <= 0:
                raise EntradaInvalida("amplitud nula: no tiene dB")
            return Decimal(20) * valor_pico.log10()
        if rbw is None or Decimal(rbw) <= 0:
            raise EntradaInvalida("la densidad necesita el RBW del espectro")
        rms = valor_pico * (factor_rms if factor_rms is not None else 1 / Decimal(2).sqrt())
        return rms / Decimal(rbw).sqrt()


def puntos_en_escala(espectro, escala: str) -> tuple:
    """Los puntos ``(f, valor)`` del espectro en la escala pedida."""
    _valida(escala)
    puntos = tuple(getattr(espectro, "puntos", ()))
    if escala == "dB":
        return tuple((Decimal(str(f)), Decimal(str(db))) for f, db in puntos)
    rbw = getattr(espectro, "rbw", None)
    fs = Decimal(str(getattr(espectro, "fs", 0) or 0))
    salida = []
    with localcontext() as ctx:
        ctx.prec = _PRECISION
        for f, db in puntos:
            f = Decimal(str(f))
            a = amplitud_desde_db(db)
            if escala == "lineal":
                salida.append((f, a))
                continue
            extremo = f == 0 or (fs > 0 and f == fs / 2)
            salida.append((f, en_escala(a, "densidad", rbw=rbw,
                                        factor_rms=Decimal(1) if extremo else None)))
    return tuple(salida)


def marcas_armonicos(resultado_thd: dict, f0, escala: str, *, rbw=None) -> tuple:
    """``((k·f0, valor, "k"), …)`` de los armónicos que ``thd`` contó."""
    _valida(escala)
    f0 = Decimal(str(f0))
    marcas = []
    for k, amplitud in sorted(resultado_thd.get("armonicos", {}).items()):
        a = Decimal(str(amplitud))
        if a <= 0 and escala == "dB":
            continue
        marcas.append((f0 * k, en_escala(a, escala, rbw=rbw), f"{k}·f0"))
    return tuple(marcas)
